import os
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from backend.app.config import get_config
from backend.app.models.schemas import TokenRequest, TokenResponse
from backend.app.routers import audio, consult, health, image
from backend.app.logging_support.json_logger import configure_logging
from backend.app.runtime.container import get_app_container
from backend.observability.metrics import PrometheusMiddleware, metrics_response
from backend.observability.tracing import configure_tracing
from backend.app.services.ocr_service import preload_ocr_model
from backend.app.services.stt_service import preload_stt_model
from backend.app.services.rag_service import preload_rag_index
from backend.app.services.llm_service import (
    close_llm_client,
    preload_llm_client,
    reset_llm_settings_provider,
    set_llm_settings_provider,
)
from backend.app.services.tts_service import close_tts_client, preload_tts_client
from backend.security.cors import get_allowed_origins
from backend.security.jwt_handler import create_access_token, decode_token, role_for_subject, token_ttl_seconds
from backend.security.rate_limit import build_limiter


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # ── startup ───────────────────────────────────────────────────────────────
    set_llm_settings_provider(lambda: get_app_container().config.llm)
    cfg = get_app_container().config
    if cfg.ai_preload_stt:
        preload_stt_model()
    if cfg.ai_preload_ocr:
        preload_ocr_model()
    if cfg.ai_preload_rag:
        preload_rag_index()
    if cfg.ai_preload_http_clients:
        preload_llm_client()
        preload_tts_client()
    yield
    # ── shutdown ───────────────────────────────────────────────────────────────
    close_llm_client()
    reset_llm_settings_provider()
    close_tts_client()


configure_logging()
app = FastAPI(title="Healthcare Device Backend", version="1.0.0", lifespan=lifespan)
configure_tracing(app)

# Load configuration and build limiter
cfg = get_app_container().config
limiter = build_limiter(max_requests_per_minute=cfg.rate_limit_per_minute)
app.state.limiter = limiter

app.add_middleware(
    CORSMiddleware,
    allow_origins=cfg.cors_allowed_origins,
    allow_credentials=True,
    allow_methods=["POST", "GET"],
    allow_headers=["Authorization", "Content-Type"],
)
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(PrometheusMiddleware)


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(_: Request, exc: RateLimitExceeded) -> JSONResponse:
    return JSONResponse(status_code=429, content={"detail": str(exc.detail)})

@app.post("/auth/token", response_model=TokenResponse)
@limiter.limit("20/minute")
def issue_token(request: Request, body: TokenRequest) -> TokenResponse:
    role = role_for_subject(body.subject)
    token = create_access_token(body.subject, role=role)
    return TokenResponse(access_token=token, expires_in=token_ttl_seconds(), role=role)


def require_jwt(authorization: str = Header(default="")) -> dict:
    if not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token",
        )
    return decode_token(authorization.split(" ", maxsplit=1)[1])


def require_role(*allowed_roles: str):
    normalized_allowed = frozenset(role.strip().lower() for role in allowed_roles if role.strip())

    def _require(token: dict = Depends(require_jwt)) -> dict:
        role = str(token.get("role", "user")).strip().lower()
        if role not in normalized_allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )
        return token

    return _require


@app.get("/metrics/internal")
def internal_metrics(_: Request) -> JSONResponse:
    return metrics_response()


@app.get("/metrics")
def metrics(request: Request, _: dict = Depends(require_role("admin"))) -> JSONResponse:
    return metrics_response()


secured_router = APIRouter()
secured_router.include_router(audio.router, dependencies=[Depends(require_jwt)])
secured_router.include_router(image.router, dependencies=[Depends(require_jwt)])
secured_router.include_router(consult.router, dependencies=[Depends(require_jwt)])

for route in health.router.routes:
    if getattr(route, "path", None) == "/health":
        limiter.exempt(route.endpoint)
        break

limiter.exempt(internal_metrics)

app.include_router(health.router)
app.include_router(secured_router)


@app.get("/")
def root(_: Request) -> dict[str, str]:
    return {"service": "healthcare-device-backend", "env": cfg.app_env}
