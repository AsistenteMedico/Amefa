import os

from slowapi import Limiter
from slowapi.util import get_remote_address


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
        default_limit = os.getenv("RATE_LIMIT_PER_MINUTE", "60") + "/minute"
    
    return Limiter(key_func=get_remote_address, default_limits=[default_limit])
