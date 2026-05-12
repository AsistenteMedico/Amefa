import uuid
import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError

from backend.app.models.schemas import ConsultAudioPayload, ConsultImagePayload, ConsultResult
from backend.app.services.guardrails_service import assess_urgency
from backend.app.services.input_validation import (
    decode_validate_and_preprocess_image_base64,
    decode_audio_pcm_base64,
    validate_audio_max_bytes,
    validate_timestamp,
)
from backend.app.services.llm_service import generate_structured_clinical_response
from backend.app.services.ocr_service import extract_text_from_image
from backend.app.services.rag_service import retrieve_context, summarize_context
from backend.app.services.stt_service import transcribe_audio
from backend.app.utils.storage import get_record, store_record

try:
    from backend.observability.metrics import (
        inc_ai_consult_degraded as _inc_ai_consult_degraded,
        observe_ai_consult_budget_remaining as _observe_ai_consult_budget_remaining,
        observe_ai_input_size as _observe_ai_input_size,
        observe_ai_stage_latency as _observe_ai_stage_latency,
    )
except Exception:  # pragma: no cover
    _inc_ai_consult_degraded = None  # type: ignore[assignment]
    _observe_ai_consult_budget_remaining = None  # type: ignore[assignment]
    _observe_ai_input_size = None  # type: ignore[assignment]
    _observe_ai_stage_latency = None  # type: ignore[assignment]

_MEDICAL_DISCLAIMER = (
    "Esta respuesta es orientativa y no sustituye una evaluacion medica profesional. "
    "Ante signos de alarma, acude a urgencias."
)
_log = logging.getLogger(__name__)


def _env_float(name: str, default: float, min_value: float = 0.0, max_value: float = 300.0) -> float:
    try:
        value = float(os.getenv(name, str(default)))
    except (ValueError, TypeError):
        value = default
    return max(min_value, min(max_value, value))


def _consult_total_budget_seconds() -> float:
    return _env_float("AI_CONSULT_TOTAL_BUDGET_SECONDS", 20.0, 0.1, 300.0)


def _consult_budget_stage_stt_seconds() -> float:
    return _env_float("AI_CONSULT_STAGE_STT_BUDGET_SECONDS", 6.0, 0.0, 300.0)


def _consult_budget_stage_ocr_seconds() -> float:
    return _env_float("AI_CONSULT_STAGE_OCR_BUDGET_SECONDS", 5.0, 0.0, 300.0)


def _consult_budget_stage_rag_seconds() -> float:
    return _env_float("AI_CONSULT_STAGE_RAG_BUDGET_SECONDS", 2.0, 0.0, 300.0)


def _consult_budget_stage_llm_seconds() -> float:
    return _env_float("AI_CONSULT_STAGE_LLM_BUDGET_SECONDS", 7.0, 0.0, 300.0)


class _ConsultBudget:
    def __init__(self, total_seconds: float):
        self.total_seconds = total_seconds
        self.started_at = time.perf_counter()

    def elapsed(self) -> float:
        return time.perf_counter() - self.started_at

    def remaining(self) -> float:
        return max(0.0, self.total_seconds - self.elapsed())


def _record_stage_metric(modality: str, stage: str, duration_seconds: float) -> None:
    if _observe_ai_stage_latency is None:
        return
    _observe_ai_stage_latency(stage, modality, duration_seconds)


def _inc_degraded_metric(modality: str, stage: str, reason: str = "budget") -> None:
    if _inc_ai_consult_degraded is None:
        return
    _inc_ai_consult_degraded(modality, stage, reason)


def _observe_input_metric(modality: str, metric: str, value: float) -> None:
    if _observe_ai_input_size is None:
        return
    _observe_ai_input_size(modality, metric, value)


def _observe_budget_metric(modality: str, stage: str, remaining_seconds: float) -> None:
    if _observe_ai_consult_budget_remaining is None:
        return
    _observe_ai_consult_budget_remaining(modality, stage, remaining_seconds)


def _run_stage(modality: str, stage: str, fn, timeout_seconds: float | None = None):
    started = time.perf_counter()
    executor: ThreadPoolExecutor | None = None
    try:
        if timeout_seconds is None or timeout_seconds <= 0:
            result = fn()
        else:
            executor = ThreadPoolExecutor(max_workers=1)
            future = executor.submit(fn)
            try:
                result = future.result(timeout=timeout_seconds)
            except FuturesTimeoutError:
                future.cancel()
                raise
        return result
    except FuturesTimeoutError as exc:
        raise TimeoutError(f"Consult stage timeout stage={stage} timeout={timeout_seconds}") from exc
    finally:
        if executor is not None:
            executor.shutdown(wait=False, cancel_futures=True)
        _record_stage_metric(modality, stage, time.perf_counter() - started)


def _should_skip_stage(modality: str, budget: _ConsultBudget, stage_name: str, required_seconds: float) -> bool:
    remaining = budget.remaining()
    _observe_budget_metric(modality, stage_name, remaining)
    if remaining <= 0:
        _log.warning("Consult budget exhausted; skipping stage=%s", stage_name)
        return True
    if required_seconds > 0 and remaining < required_seconds:
        _log.warning(
            "Consult budget low; skipping stage=%s remaining=%.3fs required=%.3fs",
            stage_name,
            remaining,
            required_seconds,
        )
        return True
    return False


def _budget_degraded_summary(query_type: str) -> str:
    return (
        f"Analisis orientativo ({query_type}) con informacion parcial por limite de tiempo de consulta"
    )


def _structured_budget_fallback(
    *,
    query_type: str,
    transcript: str,
    ocr_text: str,
    urgency_level: str,
    recommended_action: str,
    context_summary: str,
    citations: list[str],
) -> dict[str, object]:
    next_steps = [recommended_action]
    if citations:
        next_steps.append("Verificar informacion en fuentes clinicas citadas.")
    return {
        "patient_friendly_answer": (
            f"Orientacion ({query_type}): {context_summary}. "
            f"Nivel de urgencia: {urgency_level}. {recommended_action}"
        ),
        "clinical_summary": context_summary,
        "red_flags": [],
        "next_steps": next_steps,
        "confidence": "0.65",
    }


def process_consult_audio(payload: ConsultAudioPayload) -> ConsultResult:
    budget = _ConsultBudget(_consult_total_budget_seconds())

    # Validate timestamp before processing
    validate_timestamp(payload.timestamp, label="consult_audio.timestamp")
    
    raw_audio = decode_audio_pcm_base64(payload.audio_base64)
    validate_audio_max_bytes(raw_audio, label="consult_audio")
    _observe_input_metric("audio", "audio_bytes", len(raw_audio))

    if _should_skip_stage("audio", budget, "stt", _consult_budget_stage_stt_seconds()):
        _inc_degraded_metric("audio", "stt", "budget")
        transcript = (payload.transcript_hint or "").strip()
        stt_conf = 0.20
    else:
        try:
            transcript, stt_conf = _run_stage(
                "audio",
                "stt",
                lambda: transcribe_audio(raw_audio, payload.transcript_hint),
                _consult_budget_stage_stt_seconds(),
            )
        except TimeoutError:
            _inc_degraded_metric("audio", "stt", "timeout")
            transcript = (payload.transcript_hint or "").strip()
            stt_conf = 0.20

    urgency, action = assess_urgency(transcript)

    _observe_input_metric("audio", "prompt_chars", len(transcript))

    if _should_skip_stage("audio", budget, "rag", _consult_budget_stage_rag_seconds()):
        _inc_degraded_metric("audio", "rag", "budget")
        rag_chunks = []
        citations = []
        summary = _budget_degraded_summary(payload.query_type)
    else:
        def _run_rag_stage():
            rag = retrieve_context(payload.query_type, transcript, top_k=3)
            rag_chunks_local = rag.get("chunks", [])
            citations_local = rag.get("citations", [])
            summary_local = summarize_context(payload.query_type, transcript, "", rag_chunks_local)
            return rag_chunks_local, citations_local, summary_local

        try:
            rag_chunks, citations, summary = _run_stage(
                "audio",
                "rag",
                _run_rag_stage,
                _consult_budget_stage_rag_seconds(),
            )
        except TimeoutError:
            _inc_degraded_metric("audio", "rag", "timeout")
            rag_chunks = []
            citations = []
            summary = _budget_degraded_summary(payload.query_type)

    if _should_skip_stage("audio", budget, "llm", _consult_budget_stage_llm_seconds()):
        _inc_degraded_metric("audio", "llm", "budget")
        structured = _structured_budget_fallback(
            query_type=payload.query_type,
            transcript=transcript,
            ocr_text="",
            urgency_level=urgency,
            recommended_action=action,
            context_summary=summary,
            citations=citations,
        )
    else:
        try:
            structured = _run_stage(
                "audio",
                "llm",
                lambda: generate_structured_clinical_response(
                    query_type=payload.query_type,
                    transcript=transcript,
                    ocr_text="",
                    urgency_level=urgency,
                    recommended_action=action,
                    context_summary=summary,
                    citations=citations,
                ),
                _consult_budget_stage_llm_seconds(),
            )
        except TimeoutError:
            _inc_degraded_metric("audio", "llm", "timeout")
            structured = _structured_budget_fallback(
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
        language=payload.language,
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
    budget = _ConsultBudget(_consult_total_budget_seconds())

    # Validate timestamp before processing
    validate_timestamp(payload.timestamp, label="consult_image.timestamp")
    
    raw_image, width, height, ocr_input = decode_validate_and_preprocess_image_base64(payload.image_base64)
    _observe_input_metric("image", "image_bytes", len(raw_image))
    _observe_input_metric("image", "image_pixels", float(width * height))

    if _should_skip_stage("image", budget, "ocr", _consult_budget_stage_ocr_seconds()):
        _inc_degraded_metric("image", "ocr", "budget")
        ocr_text = (payload.ocr_hint or "").strip()
        ocr_conf = 0.20 if ocr_text else 0.10
    else:
        try:
            ocr_text, ocr_conf = _run_stage(
                "image",
                "ocr",
                lambda: extract_text_from_image(ocr_input, payload.ocr_hint),
                _consult_budget_stage_ocr_seconds(),
            )
        except TimeoutError:
            _inc_degraded_metric("image", "ocr", "timeout")
            ocr_text = (payload.ocr_hint or "").strip()
            ocr_conf = 0.20 if ocr_text else 0.10

    text_for_assessment = " ".join(part for part in [payload.question or "", ocr_text] if part)
    _observe_input_metric("image", "prompt_chars", len(text_for_assessment))
    urgency, action = assess_urgency(text_for_assessment)
    if _should_skip_stage("image", budget, "rag", _consult_budget_stage_rag_seconds()):
        _inc_degraded_metric("image", "rag", "budget")
        rag_chunks = []
        citations = []
        summary = _budget_degraded_summary(payload.query_type)
    else:
        def _run_rag_stage():
            rag = retrieve_context(payload.query_type, text_for_assessment, top_k=3)
            rag_chunks_local = rag.get("chunks", [])
            citations_local = rag.get("citations", [])
            summary_local = summarize_context(payload.query_type, payload.question or "", ocr_text, rag_chunks_local)
            return rag_chunks_local, citations_local, summary_local

        try:
            rag_chunks, citations, summary = _run_stage(
                "image",
                "rag",
                _run_rag_stage,
                _consult_budget_stage_rag_seconds(),
            )
        except TimeoutError:
            _inc_degraded_metric("image", "rag", "timeout")
            rag_chunks = []
            citations = []
            summary = _budget_degraded_summary(payload.query_type)

    if _should_skip_stage("image", budget, "llm", _consult_budget_stage_llm_seconds()):
        _inc_degraded_metric("image", "llm", "budget")
        structured = _structured_budget_fallback(
            query_type=payload.query_type,
            transcript=payload.question or "",
            ocr_text=ocr_text,
            urgency_level=urgency,
            recommended_action=action,
            context_summary=summary,
            citations=citations,
        )
    else:
        try:
            structured = _run_stage(
                "image",
                "llm",
                lambda: generate_structured_clinical_response(
                    query_type=payload.query_type,
                    transcript=payload.question or "",
                    ocr_text=ocr_text,
                    urgency_level=urgency,
                    recommended_action=action,
                    context_summary=summary,
                    citations=citations,
                ),
                _consult_budget_stage_llm_seconds(),
            )
        except TimeoutError:
            _inc_degraded_metric("image", "llm", "timeout")
            structured = _structured_budget_fallback(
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
        language=payload.language,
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
    language: str,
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
        "language": language,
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
