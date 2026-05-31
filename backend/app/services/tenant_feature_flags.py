from __future__ import annotations

import json
import os
import threading
import time
from typing import Any

_DEFAULT_FEATURES = {
    "async_consult": True,
}
_DEFAULT_PLAN_FEATURES = {
    "free": {
        "async_consult": True,
        "video_consult": False,
        "byok": False,
        "white_label": False,
        "billing_required": False,
    },
    "premium": {
        "async_consult": True,
        "video_consult": True,
        "byok": False,
        "white_label": False,
        "billing_required": True,
    },
    "enterprise": {
        "async_consult": True,
        "video_consult": True,
        "byok": True,
        "white_label": True,
        "billing_required": True,
    },
}
_CACHE_TTL_SECONDS = 15.0
_FEATURES_KEY_PREFIX = "ameba:tenant:features"

_redis_client: Any | None = None
_redis_lock = threading.Lock()
_cache: dict[str, tuple[float, dict[str, bool]]] = {}
_cache_lock = threading.Lock()
_memory_overrides: dict[str, dict[str, bool]] = {}
_memory_lock = threading.Lock()


def _normalize_tenant_id(tenant_id: str | None) -> str:
    normalized = (tenant_id or "").strip().lower()
    return normalized or "global"


def _normalize_feature_name(feature_name: str | None) -> str:
    normalized = (feature_name or "").strip().lower()
    if not normalized:
        raise ValueError("feature_name is required")
    allowed = set("abcdefghijklmnopqrstuvwxyz0123456789_-")
    if any(char not in allowed for char in normalized):
        raise ValueError("Invalid feature_name")
    return normalized


def _parse_bool(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


def _redis_url() -> str:
    return os.getenv("REDIS_URL", "redis://localhost:6379/0").strip()


def _cache_ttl_seconds() -> float:
    raw = os.getenv("TENANT_FEATURE_CACHE_TTL_SECONDS", str(_CACHE_TTL_SECONDS))
    try:
        value = float(raw)
    except (TypeError, ValueError):
        value = _CACHE_TTL_SECONDS
    return max(1.0, min(value, 300.0))


def _feature_key(tenant_id: str) -> str:
    return f"{_FEATURES_KEY_PREFIX}:{tenant_id}"


def _load_default_features() -> dict[str, bool]:
    defaults = dict(_DEFAULT_FEATURES)
    raw = os.getenv("TENANT_FEATURE_DEFAULTS", "").strip()
    if not raw:
        return defaults

    for part in raw.split(","):
        item = part.strip()
        if not item or "=" not in item:
            continue
        key, value = item.split("=", maxsplit=1)
        normalized_key = _normalize_feature_name(key)
        defaults[normalized_key] = _parse_bool(value)
    return defaults


def _load_plan_feature_defaults() -> dict[str, dict[str, bool]]:
    plan_defaults = {
        plan: dict(features)
        for plan, features in _DEFAULT_PLAN_FEATURES.items()
    }

    raw_json = os.getenv("TENANT_PLAN_FEATURE_DEFAULTS_JSON", "").strip()
    if not raw_json:
        return plan_defaults

    try:
        loaded = json.loads(raw_json)
    except (TypeError, ValueError):
        return plan_defaults

    if not isinstance(loaded, dict):
        return plan_defaults

    for plan, values in loaded.items():
        normalized_plan = str(plan).strip().lower() or "free"
        if not isinstance(values, dict):
            continue
        normalized_features: dict[str, bool] = {}
        for key, value in values.items():
            try:
                normalized_key = _normalize_feature_name(str(key))
            except ValueError:
                continue
            normalized_features[normalized_key] = bool(value)
        plan_defaults[normalized_plan] = normalized_features
    return plan_defaults


def get_plan_feature_defaults(plan: str) -> dict[str, bool]:
    normalized_plan = (plan or "").strip().lower() or "free"
    plan_defaults = _load_plan_feature_defaults()
    return dict(plan_defaults.get(normalized_plan, plan_defaults.get("free", {})))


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


def _cache_get(tenant_id: str) -> dict[str, bool] | None:
    now = time.monotonic()
    with _cache_lock:
        cached = _cache.get(tenant_id)
        if cached is None:
            return None
        expires_at, payload = cached
        if now > expires_at:
            _cache.pop(tenant_id, None)
            return None
        return dict(payload)


def _cache_set(tenant_id: str, payload: dict[str, bool]) -> None:
    with _cache_lock:
        _cache[tenant_id] = (time.monotonic() + _cache_ttl_seconds(), dict(payload))


def invalidate_tenant_feature_cache(tenant_id: str) -> None:
    normalized_tenant_id = _normalize_tenant_id(tenant_id)
    with _cache_lock:
        _cache.pop(normalized_tenant_id, None)


def _memory_get(tenant_id: str) -> dict[str, bool]:
    with _memory_lock:
        return dict(_memory_overrides.get(tenant_id, {}))


def _memory_set(tenant_id: str, feature_name: str, enabled: bool) -> None:
    with _memory_lock:
        current = dict(_memory_overrides.get(tenant_id, {}))
        current[feature_name] = bool(enabled)
        _memory_overrides[tenant_id] = current


def get_tenant_features(tenant_id: str) -> dict[str, bool]:
    normalized_tenant_id = _normalize_tenant_id(tenant_id)
    cached = _cache_get(normalized_tenant_id)
    if cached is not None:
        return cached

    features = _load_default_features()
    plan_name = "free"
    try:
        from backend.app.services.tenant_plan_quota import get_tenant_plan

        plan_name = get_tenant_plan(normalized_tenant_id)
    except Exception:
        plan_name = "free"

    features.update(get_plan_feature_defaults(plan_name))
    try:
        redis_client = _require_redis()
        raw = redis_client.hgetall(_feature_key(normalized_tenant_id))
        for key, value in raw.items():
            features[_normalize_feature_name(key)] = _parse_bool(value)
    except Exception:
        for key, value in _memory_get(normalized_tenant_id).items():
            features[_normalize_feature_name(key)] = bool(value)

    _cache_set(normalized_tenant_id, features)
    return features


def is_tenant_feature_enabled(tenant_id: str, feature_name: str, *, default: bool = False) -> bool:
    normalized_feature = _normalize_feature_name(feature_name)
    features = get_tenant_features(tenant_id)
    return bool(features.get(normalized_feature, default))


def set_tenant_feature(tenant_id: str, feature_name: str, enabled: bool) -> dict[str, bool]:
    normalized_tenant_id = _normalize_tenant_id(tenant_id)
    normalized_feature = _normalize_feature_name(feature_name)

    try:
        redis_client = _require_redis()
        redis_client.hset(_feature_key(normalized_tenant_id), normalized_feature, "1" if enabled else "0")
    except Exception:
        _memory_set(normalized_tenant_id, normalized_feature, enabled)

    current = get_tenant_features(normalized_tenant_id)
    current[normalized_feature] = bool(enabled)
    _cache_set(normalized_tenant_id, current)
    return current
