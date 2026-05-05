from fastapi import APIRouter

from backend.app.models.schemas import ImagePayload, ImageResult
from backend.app.services.image_processor import process_image

router = APIRouter(prefix="/image", tags=["image"])


@router.post("", response_model=ImageResult)
def ingest_image(payload: ImagePayload) -> ImageResult:
    return process_image(payload)
