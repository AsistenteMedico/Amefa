import base64
import io
import uuid

from fastapi import HTTPException, status
from PIL import Image, UnidentifiedImageError

from backend.app.models.schemas import ImagePayload, ImageResult
from backend.app.services.ai_engine import classify_image
from backend.app.utils.storage import store_record


def process_image(payload: ImagePayload) -> ImageResult:
    try:
        raw = base64.b64decode(payload.image_base64, validate=True)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="image_base64: contenido no es Base64 valido",
        )
    if len(raw) == 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="image_base64: la imagen decodificada esta vacia",
        )

    try:
        with Image.open(io.BytesIO(raw)) as img:
            img.verify()  # detecta ficheros truncados o corruptos
        with Image.open(io.BytesIO(raw)) as img:
            width, height = img.size
    except UnidentifiedImageError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="image_base64: el contenido no es una imagen reconocible (jpeg/png esperado)",
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="image_base64: imagen corrupta o truncada",
        )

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
