from __future__ import annotations

import os
import json
import threading
import time
from typing import Any

_AUDIT_KEY_PREFIX = "ameba:tenant:audit"
_MAX_EVENTS = 200
_MEMORY_EVENTS: dict[str, list[dict[str, Any]]] = {}
_MEMORY_LOCK = threading.Lock()
_REDIS_CLIENT: Any | None = None
_REDIS_LOCK = threading.Lock()


def _normalize_tenant_id(tenant_id: str | None) -> str:
    normalized = (tenant_id or "").strip().lower()
    return normalized or "global"


def _audit_key(tenant_id: str) -> str:
    return f"{_AUDIT_KEY_PREFIX}:{tenant_id}"


def _redis_url() -> str:
    return os.getenv("REDIS_URL", "redis://localhost:6379/0").strip()


def _max_events() -> int:
    raw = os.getenv("TENANT_AUDIT_MAX_EVENTS", str(_MAX_EVENTS))
    try:
        value = int(raw)
    except (TypeError, ValueError):
        value = _MAX_EVENTS
    return max(50, min(value, 5000))


def _require_redis() -> Any:
    global _REDIS_CLIENT
    if _REDIS_CLIENT is not None:
        return _REDIS_CLIENT

    with _REDIS_LOCK:
        if _REDIS_CLIENT is not None:
            return _REDIS_CLIENT

        import redis  # type: ignore[import-untyped]

        client = redis.Redis.from_url(
            _redis_url(),
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
        )
        client.ping()
        _REDIS_CLIENT = client
        return _REDIS_CLIENT


def append_tenant_audit_event(
    *,
    tenant_id: str,
    actor_subject: str,
    actor_role: str,
    action: str,
    resource: str,
    before: Any,
    after: Any,
) -> dict[str, Any]:
    normalized_tenant_id = _normalize_tenant_id(tenant_id)
    event = {
        "timestamp": int(time.time()),
        "tenant_id": normalized_tenant_id,
        "actor_subject": (actor_subject or "").strip(),
        "actor_role": (actor_role or "").strip().lower() or "user",
        "action": (action or "").strip().lower(),
        "resource": (resource or "").strip(),
        "before": before,
        "after": after,
    }

    try:
        client = _require_redis()
        key = _audit_key(normalized_tenant_id)
        client.lpush(key, json.dumps(event, ensure_ascii=False))
        client.ltrim(key, 0, _max_events() - 1)
    except Exception:
        with _MEMORY_LOCK:
            current = list(_MEMORY_EVENTS.get(normalized_tenant_id, []))
            current.insert(0, event)
            _MEMORY_EVENTS[normalized_tenant_id] = current[:_max_events()]

    return event


def get_tenant_audit_events(tenant_id: str, *, limit: int = 50) -> list[dict[str, Any]]:
    normalized_tenant_id = _normalize_tenant_id(tenant_id)
    bounded_limit = max(1, min(limit, 200))

    try:
        client = _require_redis()
        raw_items = client.lrange(_audit_key(normalized_tenant_id), 0, bounded_limit - 1)
        parsed: list[dict[str, Any]] = []
        for item in raw_items:
            loaded = json.loads(item)
            if isinstance(loaded, dict):
                parsed.append(loaded)
        return parsed
    except Exception:
        with _MEMORY_LOCK:
            current = list(_MEMORY_EVENTS.get(normalized_tenant_id, []))
        return current[:bounded_limit]
