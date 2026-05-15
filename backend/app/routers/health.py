from fastapi import APIRouter
from starlette.requests import Request

router = APIRouter(prefix="", tags=["health"])


@router.get("/health")
def health(_: Request) -> dict[str, str]:
    return {"status": "ok"}
