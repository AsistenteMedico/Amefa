import time
import logging
from typing import Callable

from fastapi import Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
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
logger = logging.getLogger("backend.http")


class PrometheusMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        start = time.perf_counter()
        response = await call_next(request)
        elapsed = time.perf_counter() - start

        route_path = request.url.path
        REQUEST_COUNTER.labels(request.method, route_path, str(response.status_code)).inc()
        REQUEST_LATENCY.labels(request.method, route_path).observe(elapsed)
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
