from __future__ import annotations

import os
import threading
import time
from datetime import datetime, timezone
from typing import Any

_DEFAULT_PLAN = "free"
_DEFAULT_PLAN_LIMITS = {
    "free": {"per_minute": 120, "per_day": 5000},
    "premium": {"per_minute": 300, "per_day": 20000},
    "enterprise": {"per_minute": 1000, "per_day": 100000},
}
_PLAN_KEY_PREFIX = "ameba:tenant:plan"
_QUOTA_KEY_PREFIX = "ameba:tenant:quota"
_USAGE_TOTAL_KEY_PREFIX = "ameba:tenant:usage"

_redis_client: Any | None = None
_redis_lock = threading.Lock()
_plan_memory: dict[str, str] = {}
_plan_memory_lock = threading.Lock()
_quota_memory: dict[str, tuple[int, float]] = {}
_quota_memory_lock = threading.Lock()
_usage_memory: dict[tuple[str, str], int] = {}
_usage_memory_lock = threading.Lock()


def _normalize_tenant_id(tenant_id: str | None) -> str:
    normalized = (tenant_id or "").strip().lower()
    return normalized or "global"


def _normalize_plan(plan: str | None) -> str:
    normalized = (plan or "").strip().lower()
    return normalized or _DEFAULT_PLAN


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


def _plan_key(tenant_id: str) -> str:
    return f"{_PLAN_KEY_PREFIX}:{tenant_id}"


def _quota_key(tenant_id: str, modality: str, window: str, window_id: str) -> str:
    return f"{_QUOTA_KEY_PREFIX}:{tenant_id}:{modality}:{window}:{window_id}"


def _usage_daily_total_key(day_id: str) -> str:
    return f"{_USAGE_TOTAL_KEY_PREFIX}:day:{day_id}:total"


def _usage_daily_modality_key(day_id: str, modality: str) -> str:
    return f"{_USAGE_TOTAL_KEY_PREFIX}:day:{day_id}:modality:{modality}"


def _plan_limits_from_env() -> dict[str, dict[str, int]]:
    limits = {name: dict(values) for name, values in _DEFAULT_PLAN_LIMITS.items()}
    raw = os.getenv("TENANT_PLAN_LIMITS", "").strip()
    if not raw:
        return limits

    # Format: free:30:500,premium:120:5000,enterprise:600:50000
    for item in raw.split(","):
        part = item.strip()
        if not part:
            continue
        bits = [chunk.strip() for chunk in part.split(":")]
        if len(bits) != 3:
            continue
        plan, per_minute_raw, per_day_raw = bits
        plan_name = _normalize_plan(plan)
        try:
            per_minute = max(1, min(int(per_minute_raw), 100000))
            per_day = max(1, min(int(per_day_raw), 10000000))
        except (TypeError, ValueError):
            continue
        limits[plan_name] = {"per_minute": per_minute, "per_day": per_day}
    return limits


def get_plan_limits(plan: str) -> dict[str, int]:
    normalized_plan = _normalize_plan(plan)
    limits = _plan_limits_from_env()
    return dict(limits.get(normalized_plan, limits[_DEFAULT_PLAN]))


def get_tenant_plan(tenant_id: str) -> str:
    normalized_tenant_id = _normalize_tenant_id(tenant_id)
    try:
        client = _require_redis()
        value = client.get(_plan_key(normalized_tenant_id))
        if value:
            return _normalize_plan(str(value))
    except Exception:
        pass

    with _plan_memory_lock:
        return _normalize_plan(_plan_memory.get(normalized_tenant_id, _DEFAULT_PLAN))


def set_tenant_plan(tenant_id: str, plan: str) -> str:
    normalized_tenant_id = _normalize_tenant_id(tenant_id)
    normalized_plan = _normalize_plan(plan)
    limits = _plan_limits_from_env()
    if normalized_plan not in limits:
        raise ValueError("Unknown tenant plan")

    try:
        client = _require_redis()
        client.set(_plan_key(normalized_tenant_id), normalized_plan)
    except Exception:
        with _plan_memory_lock:
            _plan_memory[normalized_tenant_id] = normalized_plan

    return normalized_plan


def _current_windows() -> tuple[str, str]:
    now_utc = datetime.now(timezone.utc)
    minute_id = now_utc.strftime("%Y%m%d%H%M")
    day_id = now_utc.strftime("%Y%m%d")
    return minute_id, day_id


def _current_day_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d")


def _memory_check_and_consume(tenant_id: str, modality: str, plan: str, limits: dict[str, int]) -> dict[str, int | str | bool]:
    minute_id, day_id = _current_windows()
    now = time.time()

    minute_key = _quota_key(tenant_id, modality, "minute", minute_id)
    day_key = _quota_key(tenant_id, modality, "day", day_id)

    with _quota_memory_lock:
        minute_count, minute_exp = _quota_memory.get(minute_key, (0, now + 120))
        if now > minute_exp:
            minute_count = 0
        day_count, day_exp = _quota_memory.get(day_key, (0, now + 172800))
        if now > day_exp:
            day_count = 0

        minute_next = minute_count + 1
        day_next = day_count + 1
        allowed = minute_next <= limits["per_minute"] and day_next <= limits["per_day"]

        if allowed:
            _quota_memory[minute_key] = (minute_next, now + 120)
            _quota_memory[day_key] = (day_next, now + 172800)

    return {
        "allowed": allowed,
        "plan": plan,
        "per_minute_limit": limits["per_minute"],
        "per_day_limit": limits["per_day"],
        "used_minute": minute_next if allowed else minute_count,
        "used_day": day_next if allowed else day_count,
        "remaining_minute": max(0, limits["per_minute"] - (minute_next if allowed else minute_count)),
        "remaining_day": max(0, limits["per_day"] - (day_next if allowed else day_count)),
    }


def _memory_quota_usage(tenant_id: str, modality: str, limits: dict[str, int]) -> dict[str, int]:
    minute_id, day_id = _current_windows()
    now = time.time()

    minute_key = _quota_key(tenant_id, modality, "minute", minute_id)
    day_key = _quota_key(tenant_id, modality, "day", day_id)

    with _quota_memory_lock:
        minute_count, minute_exp = _quota_memory.get(minute_key, (0, now + 120))
        if now > minute_exp:
            minute_count = 0
        day_count, day_exp = _quota_memory.get(day_key, (0, now + 172800))
        if now > day_exp:
            day_count = 0

    return {
        "used_minute": minute_count,
        "used_day": day_count,
        "remaining_minute": max(0, limits["per_minute"] - minute_count),
        "remaining_day": max(0, limits["per_day"] - day_count),
    }


def check_and_consume_tenant_quota(tenant_id: str, modality: str) -> dict[str, int | str | bool]:
    normalized_tenant_id = _normalize_tenant_id(tenant_id)
    normalized_modality = (modality or "").strip().lower() or "unknown"

    plan = get_tenant_plan(normalized_tenant_id)
    limits = get_plan_limits(plan)
    minute_id, day_id = _current_windows()

    try:
        client = _require_redis()
        minute_key = _quota_key(normalized_tenant_id, normalized_modality, "minute", minute_id)
        day_key = _quota_key(normalized_tenant_id, normalized_modality, "day", day_id)

        pipe = client.pipeline()
        pipe.incr(minute_key)
        pipe.expire(minute_key, 120)
        pipe.incr(day_key)
        pipe.expire(day_key, 172800)
        result = pipe.execute()

        minute_count = int(result[0])
        day_count = int(result[2])
        allowed = minute_count <= limits["per_minute"] and day_count <= limits["per_day"]

        return {
            "allowed": allowed,
            "plan": plan,
            "per_minute_limit": limits["per_minute"],
            "per_day_limit": limits["per_day"],
            "used_minute": minute_count,
            "used_day": day_count,
            "remaining_minute": max(0, limits["per_minute"] - minute_count),
            "remaining_day": max(0, limits["per_day"] - day_count),
        }
    except Exception:
        return _memory_check_and_consume(normalized_tenant_id, normalized_modality, plan, limits)


def record_tenant_usage_event(tenant_id: str, modality: str, amount: int = 1) -> None:
    normalized_tenant_id = _normalize_tenant_id(tenant_id)
    normalized_modality = (modality or "").strip().lower() or "unknown"
    increment = max(1, int(amount))
    day_id = _current_day_id()

    try:
        client = _require_redis()
        client.zincrby(_usage_daily_total_key(day_id), increment, normalized_tenant_id)
        client.zincrby(_usage_daily_modality_key(day_id, normalized_modality), increment, normalized_tenant_id)
        return
    except Exception:
        pass

    with _usage_memory_lock:
        total_key = (day_id, "total")
        modality_key = (day_id, normalized_modality)
        _usage_memory[(str(total_key), normalized_tenant_id)] = _usage_memory.get((str(total_key), normalized_tenant_id), 0) + increment
        _usage_memory[(str(modality_key), normalized_tenant_id)] = _usage_memory.get((str(modality_key), normalized_tenant_id), 0) + increment


def get_top_tenants_usage(*, limit: int = 10, modality: str | None = None) -> list[dict[str, int | str]]:
    bounded_limit = max(1, min(int(limit), 100))
    normalized_modality = (modality or "").strip().lower()
    day_id = _current_day_id()

    try:
        client = _require_redis()
        key = _usage_daily_total_key(day_id)
        if normalized_modality:
            key = _usage_daily_modality_key(day_id, normalized_modality)
        rows = client.zrevrange(key, 0, bounded_limit - 1, withscores=True)
        return [
            {
                "tenant_id": str(tenant_id),
                "usage_count": int(score),
            }
            for tenant_id, score in rows
        ]
    except Exception:
        pass

    entries: list[tuple[str, int]] = []
    with _usage_memory_lock:
        for (bucket, tenant_id), count in _usage_memory.items():
            expected_bucket = str((day_id, normalized_modality or "total"))
            if bucket != expected_bucket:
                continue
            entries.append((tenant_id, int(count)))

    entries.sort(key=lambda item: item[1], reverse=True)
    return [
        {"tenant_id": tenant_id, "usage_count": count}
        for tenant_id, count in entries[:bounded_limit]
    ]


def get_tenant_quota_usage(tenant_id: str, *, modalities: tuple[str, ...] = ("text", "audio", "image")) -> dict[str, Any]:
    normalized_tenant_id = _normalize_tenant_id(tenant_id)
    plan = get_tenant_plan(normalized_tenant_id)
    limits = get_plan_limits(plan)
    minute_id, day_id = _current_windows()

    usage_by_modality: dict[str, dict[str, int]] = {}

    try:
        client = _require_redis()
        for modality in modalities:
            normalized_modality = (modality or "").strip().lower() or "unknown"
            minute_key = _quota_key(normalized_tenant_id, normalized_modality, "minute", minute_id)
            day_key = _quota_key(normalized_tenant_id, normalized_modality, "day", day_id)
            raw_minute, raw_day = client.mget(minute_key, day_key)
            minute_count = int(raw_minute or 0)
            day_count = int(raw_day or 0)
            usage_by_modality[normalized_modality] = {
                "used_minute": minute_count,
                "used_day": day_count,
                "remaining_minute": max(0, limits["per_minute"] - minute_count),
                "remaining_day": max(0, limits["per_day"] - day_count),
            }
    except Exception:
        for modality in modalities:
            normalized_modality = (modality or "").strip().lower() or "unknown"
            usage_by_modality[normalized_modality] = _memory_quota_usage(
                normalized_tenant_id,
                normalized_modality,
                limits,
            )

    return {
        "tenant_id": normalized_tenant_id,
        "plan": plan,
        "per_minute_limit": limits["per_minute"],
        "per_day_limit": limits["per_day"],
        "usage": usage_by_modality,
    }
