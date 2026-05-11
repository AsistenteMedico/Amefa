import uuid

from backend.app.models.schemas import ImagePayload, ImageResult
from backend.app.services.ai_engine import classify_image
from backend.app.services.input_validation import decode_and_validate_image_base64, validate_timestamp
from backend.app.utils.storage import store_record


def process_image(payload: ImagePayload) -> ImageResult:
    # Validate timestamp before processing
    validate_timestamp(payload.timestamp, label="image.timestamp")
    
    raw, width, height = decode_and_validate_image_base64(payload.image_base64)

    ai_label, ai_confidence = classify_image(raw, payload.format)

    record_id = str(uuid.uuid4())
    record = {
        "record_id": record_id,
        "device_id": payload.device_id,
        "timestamp": payload.timestamp,
        "size_bytes": len(raw),
        "width": width,
        "height": height,
        "ai_label": ai_label,
        "ai_confidence": ai_confidence,
    }
    store_record("image", record_id, record)

    return ImageResult(
        record_id=record_id,
        device_id=payload.device_id,
        timestamp=payload.timestamp,
        size_bytes=len(raw),
        width=width,
        height=height,
        ai_label=ai_label,
        ai_confidence=ai_confidence,
    )
