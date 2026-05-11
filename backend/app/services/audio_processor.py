import uuid

from backend.app.models.schemas import AudioPayload, AudioResult
from backend.app.services.ai_engine import classify_audio
from backend.app.services.input_validation import (
    decode_audio_pcm_base64,
    validate_audio_duration_bytes,
    validate_timestamp,
)
from backend.app.utils.storage import store_record


def process_audio(payload: AudioPayload) -> AudioResult:
    # Validate timestamp before processing
    validate_timestamp(payload.timestamp, label="audio.timestamp")

    raw = decode_audio_pcm_base64(payload.audio_base64)
    duration_seconds = validate_audio_duration_bytes(
        raw,
        sample_rate=payload.sample_rate,
        channels=payload.channels,
        label="audio",
    )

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
