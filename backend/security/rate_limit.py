import os

from slowapi import Limiter
from slowapi.util import get_remote_address


def build_limiter() -> Limiter:
    default_limit = os.getenv("RATE_LIMIT_PER_MINUTE", "60/minute")
    return Limiter(key_func=get_remote_address, default_limits=[default_limit])
