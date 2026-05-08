import base64
import uuid

from fastapi import HTTPException, status

from backend.app.models.schemas import ConsultAudioPayload, ConsultImagePayload, ConsultResult
from backend.app.services.guardrails_service import assess_urgency
from backend.app.services.llm_service import generate_structured_clinical_response
from backend.app.services.ocr_service import extract_text_from_image
from backend.app.services.rag_service import retrieve_context, summarize_context
from backend.app.services.stt_service import transcribe_audio
from backend.app.utils.storage import get_record, store_record

_MEDICAL_DISCLAIMER = (
    "Esta respuesta es orientativa y no sustituye una evaluacion medica profesional. "
    "Ante signos de alarma, acude a urgencias."
)


def process_consult_audio(payload: ConsultAudioPayload) -> ConsultResult:
    try:
        raw_audio = base64.b64decode(payload.audio_base64, validate=True)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="audio_base64: contenido no es Base64 valido",
        )
    if len(raw_audio) == 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="audio_base64: el audio decodificado esta vacio",
        )
    transcript, stt_conf = transcribe_audio(raw_audio, payload.transcript_hint)

    urgency, action = assess_urgency(transcript)
    rag = retrieve_context(payload.query_type, transcript, top_k=3)
    rag_chunks = rag.get("chunks", [])
    citations = rag.get("citations", [])
    summary = summarize_context(payload.query_type, transcript, "", rag_chunks)

    structured = generate_structured_clinical_response(
        query_type=payload.query_type,
        transcript=transcript,
        ocr_text="",
        urgency_level=urgency,
        recommended_action=action,
        context_summary=summary,
        citations=citations,
    )

    response_text = str(structured.get("patient_friendly_answer", "")).strip() or (
        f"{summary}. Recomendacion: {action}"
    )

    return _persist_result(
        device_id=payload.device_id,
        timestamp=payload.timestamp,
        modality="audio",
        query_type=payload.query_type,
        transcript=transcript,
        ocr_text="",
        response_text=response_text,
        urgency_level=urgency,
        recommended_action=action,
        citations=list(citations),
        structured_response=_normalize_structured(structured),
        ai_confidence=round(stt_conf, 3),
    )


def process_consult_image(payload: ConsultImagePayload) -> ConsultResult:
    try:
        raw_image = base64.b64decode(payload.image_base64, validate=True)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="image_base64: contenido no es Base64 valido",
        )
    if len(raw_image) == 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="image_base64: la imagen decodificada esta vacia",
        )
    ocr_text, ocr_conf = extract_text_from_image(raw_image, payload.ocr_hint)

    text_for_assessment = " ".join(part for part in [payload.question or "", ocr_text] if part)
    urgency, action = assess_urgency(text_for_assessment)
    rag = retrieve_context(payload.query_type, text_for_assessment, top_k=3)
    rag_chunks = rag.get("chunks", [])
    citations = rag.get("citations", [])
    summary = summarize_context(payload.query_type, payload.question or "", ocr_text, rag_chunks)

    structured = generate_structured_clinical_response(
        query_type=payload.query_type,
        transcript=payload.question or "",
        ocr_text=ocr_text,
        urgency_level=urgency,
        recommended_action=action,
        context_summary=summary,
        citations=citations,
    )

    response_text = str(structured.get("patient_friendly_answer", "")).strip() or (
        f"{summary}. Recomendacion: {action}"
    )

    return _persist_result(
        device_id=payload.device_id,
        timestamp=payload.timestamp,
        modality="image",
        query_type=payload.query_type,
        transcript=payload.question or "",
        ocr_text=ocr_text,
        response_text=response_text,
        urgency_level=urgency,
        recommended_action=action,
        citations=list(citations),
        structured_response=_normalize_structured(structured),
        ai_confidence=round(ocr_conf, 3),
    )


def get_consult_result(consult_id: str) -> ConsultResult | None:
    record = get_record("consult", consult_id)
    if not record:
        return None
    return ConsultResult(**record)


def _persist_result(
    *,
    device_id: str,
    timestamp: int,
    modality: str,
    query_type: str,
    transcript: str,
    ocr_text: str,
    response_text: str,
    urgency_level: str,
    recommended_action: str,
    citations: list[str],
    structured_response: dict[str, str | list[str]],
    ai_confidence: float,
) -> ConsultResult:
    consult_id = str(uuid.uuid4())
    record = {
        "status": "completed",
        "consult_id": consult_id,
        "device_id": device_id,
        "timestamp": timestamp,
        "modality": modality,
        "query_type": query_type,
        "transcript": transcript,
        "ocr_text": ocr_text,
        "response_text": response_text,
        "urgency_level": urgency_level,
        "recommended_action": recommended_action,
        "disclaimer": _MEDICAL_DISCLAIMER,
        "citations": citations,
        "structured_response": structured_response,
        "ai_confidence": ai_confidence,
    }
    store_record("consult", consult_id, record)
    return ConsultResult(**record)


def _normalize_structured(
    structured: dict[str, object],
) -> dict[str, str | list[str]]:
    return {
        "patient_friendly_answer": str(structured.get("patient_friendly_answer", "")),
        "clinical_summary": str(structured.get("clinical_summary", "")),
        "confidence": str(structured.get("confidence", "0.70")),
        "red_flags": [str(item) for item in structured.get("red_flags", [])] if isinstance(structured.get("red_flags", []), list) else [],
        "next_steps": [str(item) for item in structured.get("next_steps", [])] if isinstance(structured.get("next_steps", []), list) else [],
    }
