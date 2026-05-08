import base64
import uuid

from fastapi import HTTPException, status

from backend.app.models.schemas import AudioPayload, AudioResult
from backend.app.services.ai_engine import classify_audio
from backend.app.utils.storage import store_record


def process_audio(payload: AudioPayload) -> AudioResult:
    try:
        raw = base64.b64decode(payload.audio_base64, validate=True)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="audio_base64: contenido no es Base64 valido",
        )
    if len(raw) == 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="audio_base64: el audio decodificado esta vacio",
        )
    # PCM 16-bit requires an even number of bytes.
    if len(raw) % 2 != 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="audio_base64: longitud de bytes impar; se esperan muestras PCM 16-bit",
        )

    # Duration from raw 16-bit PCM (2 bytes/sample).
    bytes_per_sample = 2
    total_samples = len(raw) / (bytes_per_sample * payload.channels)
    duration_seconds = round(total_samples / payload.sample_rate, 6)

    ai_label, ai_confidence = classify_audio(raw, payload.sample_rate, payload.channels)

    record_id = str(uuid.uuid4())
    record = {
        "record_id": record_id,
        "device_id": payload.device_id,
        "timestamp": payload.timestamp,
        "duration_seconds": duration_seconds,
        "ai_label": ai_label,
        "ai_confidence": ai_confidence,
    }
    store_record("audio", record_id, record)

    return AudioResult(
        record_id=record_id,
        device_id=payload.device_id,
        timestamp=payload.timestamp,
        duration_seconds=duration_seconds,
        ai_label=ai_label,
        ai_confidence=ai_confidence,
    )
