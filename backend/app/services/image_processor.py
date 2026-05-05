import base64
import io
import uuid

from PIL import Image

from backend.app.models.schemas import ImagePayload, ImageResult
from backend.app.services.ai_engine import classify_image
from backend.app.utils.storage import store_record


def process_image(payload: ImagePayload) -> ImageResult:
    raw = base64.b64decode(payload.image_base64)

    try:
        with Image.open(io.BytesIO(raw)) as img:
            width, height = img.size
    except Exception:
        width, height = 0, 0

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
