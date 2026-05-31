import logging
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import APIRouter, Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from backend.app.config import get_config
from backend.app.models.schemas import TokenRequest, TokenResponse
from backend.app.routers import audio, billing, consult, health, image, tenant_byok, tenant_features, tenant_plans
from backend.app.logging_support.json_logger import configure_logging
from backend.app.runtime.container import get_app_container
from backend.observability.metrics import PrometheusMiddleware, inc_llm_probe_event, metrics_response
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
from backend.security.access_control import require_role
from backend.security.cors import get_allowed_origins
from backend.security.jwt_handler import create_access_token, role_for_subject, token_ttl_seconds
from backend.security.rate_limit import build_limiter


_error_log = logging.getLogger("backend.error")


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
    try:
        request_path = _.url.path
    except Exception:
        request_path = ""
    if request_path == "/health/llm-probe":
        inc_llm_probe_event("unknown", "rate_limited")
    return JSONResponse(status_code=429, content={"detail": str(exc.detail)})


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    request_id = request.headers.get("X-Request-ID", str(uuid4()))
    _error_log.error(
        "Unhandled exception",
        extra={
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "status_code": 500,
        },
        exc_info=(type(exc), exc, exc.__traceback__),
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
        headers={"X-Request-ID": request_id},
    )

@app.post("/auth/token", response_model=TokenResponse)
@limiter.limit("20/minute")
def issue_token(request: Request, body: TokenRequest) -> TokenResponse:
    role = role_for_subject(body.subject)
    token = create_access_token(body.subject, role=role)
    return TokenResponse(access_token=token, expires_in=token_ttl_seconds(), role=role)


@app.get("/metrics/internal")
def internal_metrics(_: Request) -> JSONResponse:
    return metrics_response()


@app.get("/metrics")
def metrics(request: Request, _: dict = Depends(require_role("admin"))) -> JSONResponse:
    return metrics_response()


secured_router = APIRouter()
secured_router.include_router(audio.router)
secured_router.include_router(image.router)
secured_router.include_router(consult.router)
secured_router.include_router(tenant_features.router)
secured_router.include_router(tenant_plans.router)
secured_router.include_router(tenant_byok.router)
secured_router.include_router(billing.router)

for route in secured_router.routes:
    if getattr(route, "path", None) == "/health/llm-probe":
        limiter.limit("10/minute")(route.endpoint)
        break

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
