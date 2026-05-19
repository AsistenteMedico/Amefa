from typing import Any

from fastapi import APIRouter, Depends

from backend.app.models.schemas import ImagePayload, ImageResult
from backend.app.services.image_processor import process_image
from backend.security.access_control import ensure_device_access, require_jwt

router = APIRouter(prefix="/image", tags=["image"])


@router.post("", response_model=ImageResult)
def ingest_image(payload: ImagePayload, token: dict[str, Any] = Depends(require_jwt)) -> ImageResult:
    ensure_device_access(token, payload.device_id)
    return process_image(payload)
