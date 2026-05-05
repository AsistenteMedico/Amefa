from fastapi import APIRouter

from backend.app.models.schemas import AudioPayload, AudioResult
from backend.app.services.audio_processor import process_audio

router = APIRouter(prefix="/audio", tags=["audio"])


@router.post("", response_model=AudioResult)
def ingest_audio(payload: AudioPayload) -> AudioResult:
    return process_audio(payload)
