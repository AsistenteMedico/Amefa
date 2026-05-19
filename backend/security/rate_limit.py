import os
import ipaddress

from slowapi import Limiter
from slowapi.util import get_remote_address
from starlette.requests import Request


def _client_ip_from_proxy_headers(request: Request) -> str | None:
    xff = request.headers.get("x-forwarded-for", "").strip()
    if xff:
        first = xff.split(",", maxsplit=1)[0].strip()
        try:
            ipaddress.ip_address(first)
            return first
        except ValueError:
            pass

    xri = request.headers.get("x-real-ip", "").strip()
    if xri:
        try:
            ipaddress.ip_address(xri)
            return xri
        except ValueError:
            pass
    return None


def _rate_limit_key_func(request: Request) -> str:
    trust_proxy = os.getenv("RATE_LIMIT_TRUST_PROXY", "true").lower() == "true"
    if trust_proxy:
        proxy_ip = _client_ip_from_proxy_headers(request)
        if proxy_ip:
            return proxy_ip
    # SlowAPI expects a valid string key; if request.client is unavailable,
    # fall back to a deterministic sentinel to avoid middleware crashes.
    return get_remote_address(request) or "unknown-client"


def _default_limit_from_env() -> str:
    raw_value = (os.getenv("RATE_LIMIT_PER_MINUTE", "60") or "60").strip().lower()
    if raw_value.endswith("/minute"):
        raw_value = raw_value[: -len("/minute")].strip()
    requests_per_minute = int(raw_value)
    return f"{requests_per_minute}/minute"


def build_limiter(max_requests_per_minute: int | None = None) -> Limiter:
    """
    Build a rate limiter.
    
    Args:
        max_requests_per_minute: Max requests per minute per IP.
                                If None, uses RATE_LIMIT_PER_MINUTE env var (default 60).
    """
    if max_requests_per_minute is not None:
        default_limit = f"{max_requests_per_minute}/minute"
    else:
        default_limit = _default_limit_from_env()
    
    return Limiter(key_func=_rate_limit_key_func, default_limits=[default_limit])
