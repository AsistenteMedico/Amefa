from __future__ import annotations

import json
import os
import threading
import time
from typing import Any

_PROFILE_KEY_PREFIX = "ameba:tenant:billing-profile"

_redis_client: Any | None = None
_redis_lock = threading.Lock()
_memory_profiles: dict[str, dict[str, Any]] = {}
_memory_lock = threading.Lock()


def _normalize_tenant_id(tenant_id: str | None) -> str:
    normalized = (tenant_id or "").strip().lower()
    return normalized or "global"


def _redis_url() -> str:
    return os.getenv("REDIS_URL", "redis://localhost:6379/0").strip()


def _require_redis() -> Any:
    global _redis_client
    if _redis_client is not None:
        return _redis_client

    with _redis_lock:
        if _redis_client is not None:
            return _redis_client

        import redis  # type: ignore[import-untyped]

        client = redis.Redis.from_url(
            _redis_url(),
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
        )
        client.ping()
        _redis_client = client
        return _redis_client


def _profile_key(tenant_id: str) -> str:
    return f"{_PROFILE_KEY_PREFIX}:{tenant_id}"


def _now_epoch() -> int:
    return int(time.time())


def get_tenant_billing_profile(tenant_id: str) -> dict[str, Any] | None:
    normalized_tenant_id = _normalize_tenant_id(tenant_id)
    try:
        client = _require_redis()
        raw = client.get(_profile_key(normalized_tenant_id))
        if not raw:
            return None
        loaded = json.loads(raw)
        return loaded if isinstance(loaded, dict) else None
    except Exception:
        with _memory_lock:
            current = _memory_profiles.get(normalized_tenant_id)
            return dict(current) if isinstance(current, dict) else None


def set_tenant_billing_profile(
    tenant_id: str,
    *,
    provider: str,
    customer_id: str | None,
    subscription_id: str | None,
    price_id: str | None,
    status: str | None,
    billing_plan: str | None,
) -> dict[str, Any]:
    normalized_tenant_id = _normalize_tenant_id(tenant_id)
    profile = {
        "tenant_id": normalized_tenant_id,
        "provider": (provider or "stripe").strip().lower() or "stripe",
        "customer_id": (customer_id or "").strip() or None,
        "subscription_id": (subscription_id or "").strip() or None,
        "price_id": (price_id or "").strip() or None,
        "status": (status or "").strip().lower() or None,
        "billing_plan": (billing_plan or "").strip().lower() or None,
        "updated_at": _now_epoch(),
    }

    try:
        client = _require_redis()
        client.set(_profile_key(normalized_tenant_id), json.dumps(profile, ensure_ascii=False))
    except Exception:
        with _memory_lock:
            _memory_profiles[normalized_tenant_id] = dict(profile)

    return profile
