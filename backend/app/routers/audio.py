from typing import Any

from fastapi import APIRouter, Depends

from backend.app.models.schemas import AudioPayload, AudioResult
from backend.app.services.audio_processor import process_audio
from backend.security.access_control import ensure_device_access, require_jwt

router = APIRouter(prefix="/audio", tags=["audio"])


@router.post("", response_model=AudioResult)
def ingest_audio(payload: AudioPayload, token: dict[str, Any] = Depends(require_jwt)) -> AudioResult:
    ensure_device_access(token, payload.device_id)
    return process_audio(payload)
