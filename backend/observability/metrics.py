import time
import logging
import os
from typing import Callable

from fastapi import Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from starlette.middleware.base import BaseHTTPMiddleware

REQUEST_COUNTER = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "path", "status"],
)
REQUEST_LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "path"],
)
# Retry-level counters for AI services.
# Labels:
#   service  — "llm" | "tts"
#   outcome  — "retried"   (a transient error was retried)
#            | "exhausted" (all attempts failed)
AI_RETRY_COUNTER = Counter(
    "ai_service_retry_total",
    "AI service retry attempts",
    ["service", "outcome"],
)
AI_STAGE_LATENCY = Histogram(
    "ai_stage_duration_seconds",
    "AI stage execution duration in seconds",
    ["stage", "modality"],
)
AI_CONSULT_DEGRADED_COUNTER = Counter(
    "ai_consult_degraded_total",
    "Consult requests degraded due to guardrails/time budgets",
    ["modality", "stage", "reason"],
)
AI_INPUT_SIZE = Histogram(
    "ai_input_size",
    "Input size observed in AI consult paths",
    ["modality", "metric"],
)
AI_OCR_FALLBACK_COUNTER = Counter(
    "ai_ocr_fallback_total",
    "OCR fallback outcomes by engine",
    ["from_engine", "to_engine", "outcome"],
)
AI_CIRCUIT_BREAKER_EVENTS = Counter(
    "ai_circuit_breaker_events_total",
    "Circuit breaker events for AI integrations",
    ["service", "event"],
)
AI_CONSULT_BUDGET_REMAINING = Histogram(
    "ai_consult_budget_remaining_seconds",
    "Remaining consult budget seen before each stage decision",
    ["modality", "stage"],
)
AI_STAGE_INFLIGHT = Gauge(
    "ai_stage_inflight",
    "Current in-flight consult stage operations",
    ["stage", "modality"],
)
TENANT_QUOTA_EVENTS = Counter(
    "tenant_quota_events_total",
    "Tenant quota evaluations by plan and outcome",
    ["tenant_id", "plan", "modality", "outcome"],
)
TENANT_QUOTA_REMAINING = Gauge(
    "tenant_quota_remaining",
    "Remaining tenant quota after each evaluated request",
    ["tenant_id", "plan", "modality", "window"],
)
LLM_PROBE_EVENTS = Counter(
    "llm_probe_events_total",
    "Admin LLM probe outcomes by provider and result",
    ["provider", "result"],
)
logger = logging.getLogger("backend.http")

# ── Storage layer ─────────────────────────────────────────────────────────────
STORAGE_OPERATION_LATENCY = Histogram(
    "storage_operation_duration_seconds",
    "Latencia de operaciones de storage por backend y tipo",
    ["backend", "op"],
    buckets=[0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1.0],
)
STORAGE_ERRORS = Counter(
    "storage_errors_total",
    "Errores en operaciones de storage",
    ["backend", "op"],
)

# ── RAG layer ─────────────────────────────────────────────────────────────────
RAG_RETRIEVAL_LATENCY = Histogram(
    "rag_retrieval_duration_seconds",
    "Latencia de búsqueda RAG",
    ["method"],  # "faiss" | "lexical"
    buckets=[0.001, 0.005, 0.01, 0.05, 0.1, 0.5],
)
RAG_RETRIEVAL_HITS = Counter(
    "rag_retrieval_hits_total",
    "Resultados de recuperación RAG por método",
    ["method"],  # "faiss" | "lexical" | "empty"
)
RAG_INDEX_LOAD = Counter(
    "rag_index_load_total",
    "Cargas/reconstrucciones del índice RAG",
    ["source"],  # "disk" | "built"
)

# ── LLM cache layer ───────────────────────────────────────────────────────────
LLM_CACHE_OPS = Counter(
    "llm_cache_ops_total",
    "Operaciones de caché de respuestas LLM",
    ["result"],  # "hit" | "miss" | "set" | "error"
)


def _request_log_enabled() -> bool:
    return os.getenv("AI_HTTP_REQUEST_LOG_ENABLED", "false").lower() == "true"


class PrometheusMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        start = time.perf_counter()
        response = await call_next(request)
        elapsed = time.perf_counter() - start

        route_path = request.url.path
        REQUEST_COUNTER.labels(request.method, route_path, str(response.status_code)).inc()
        REQUEST_LATENCY.labels(request.method, route_path).observe(elapsed)
        if _request_log_enabled() and logger.isEnabledFor(logging.INFO):
            logger.info(
                "request_processed method=%s path=%s status=%s duration_ms=%.2f",
                request.method,
                route_path,
                response.status_code,
                elapsed * 1000,
            )
        return response


def metrics_response() -> Response:
    data = generate_latest()
    return Response(content=data, media_type=CONTENT_TYPE_LATEST)


def observe_ai_stage_latency(stage: str, modality: str, duration_seconds: float) -> None:
    AI_STAGE_LATENCY.labels(stage, modality).observe(max(0.0, float(duration_seconds)))


def inc_ai_consult_degraded(modality: str, stage: str, reason: str = "budget") -> None:
    AI_CONSULT_DEGRADED_COUNTER.labels(modality, stage, reason).inc()


def observe_ai_input_size(modality: str, metric: str, value: float) -> None:
    AI_INPUT_SIZE.labels(modality, metric).observe(max(0.0, float(value)))


def inc_ai_ocr_fallback(from_engine: str, to_engine: str, outcome: str) -> None:
    AI_OCR_FALLBACK_COUNTER.labels(from_engine, to_engine, outcome).inc()


def inc_ai_circuit_breaker_event(service: str, event: str) -> None:
    AI_CIRCUIT_BREAKER_EVENTS.labels(service, event).inc()


def observe_ai_consult_budget_remaining(modality: str, stage: str, remaining_seconds: float) -> None:
    AI_CONSULT_BUDGET_REMAINING.labels(modality, stage).observe(max(0.0, float(remaining_seconds)))


def set_ai_stage_inflight(stage: str, modality: str, value: int) -> None:
    AI_STAGE_INFLIGHT.labels(stage, modality).set(max(0, int(value)))


def inc_tenant_quota_event(tenant_id: str, plan: str, modality: str, outcome: str) -> None:
    TENANT_QUOTA_EVENTS.labels(tenant_id, plan, modality, outcome).inc()


def set_tenant_quota_remaining(tenant_id: str, plan: str, modality: str, window: str, value: int) -> None:
    TENANT_QUOTA_REMAINING.labels(tenant_id, plan, modality, window).set(max(0, int(value)))


def inc_llm_probe_event(provider: str, result: str) -> None:
    normalized_provider = (provider or "unknown").strip().lower() or "unknown"
    normalized_result = (result or "error").strip().lower() or "error"
    LLM_PROBE_EVENTS.labels(normalized_provider, normalized_result).inc()
