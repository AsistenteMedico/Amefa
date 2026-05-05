from fastapi import APIRouter, HTTPException, status
from fastapi.responses import Response

from backend.app.models.schemas import ConsultAudioPayload, ConsultImagePayload, ConsultResult
from backend.app.services.consult_service import (
    get_consult_result,
    process_consult_audio,
    process_consult_image,
)
from backend.app.services.tts_service import synthesize_speech, tts_enabled

router = APIRouter(prefix="/consult", tags=["consult"])


@router.post("/audio", response_model=ConsultResult)
def consult_audio(payload: ConsultAudioPayload) -> ConsultResult:
    return process_consult_audio(payload)


@router.post("/image", response_model=ConsultResult)
def consult_image(payload: ConsultImagePayload) -> ConsultResult:
    return process_consult_image(payload)


@router.get("/{consult_id}", response_model=ConsultResult)
def consult_by_id(consult_id: str) -> ConsultResult:
    record = get_consult_result(consult_id)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Consult not found")
    return record


@router.get("/{consult_id}/tts", response_class=Response)
def consult_tts(consult_id: str) -> Response:
    """Devuelve la respuesta clínica en formato audio WAV sintetizado (TTS)."""
    if not tts_enabled():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="TTS service not enabled. Set AI_TTS_ENABLED=true and start with --profile tts.",
        )
    record = get_consult_result(consult_id)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Consult not found")
    text = record.response_text or ""
    if not text.strip():
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="No response text to synthesize")
    wav_bytes = synthesize_speech(text, language=getattr(record, "language", "es"))
    if not wav_bytes:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="TTS synthesis failed — check TTS service logs.",
        )
    return Response(content=wav_bytes, media_type="audio/wav")
