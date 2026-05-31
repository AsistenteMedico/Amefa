from __future__ import annotations

import hashlib
import hmac
import json
import os
import threading
import time
from typing import Any

_IDEMPOTENCY_KEY_PREFIX = "ameba:billing:webhook:event"

_redis_client: Any | None = None
_redis_lock = threading.Lock()
_seen_events_memory: dict[str, float] = {}
_seen_events_lock = threading.Lock()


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


def _event_ttl_seconds() -> int:
    raw = os.getenv("BILLING_WEBHOOK_EVENT_TTL_SECONDS", "604800")
    try:
        value = int(raw)
    except (TypeError, ValueError):
        value = 604800
    return max(3600, min(value, 30 * 24 * 3600))


def _normalize_signature_header(header_value: str | None) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for item in (header_value or "").split(","):
        part = item.strip()
        if "=" not in part:
            continue
        key, value = part.split("=", maxsplit=1)
        parsed[key.strip()] = value.strip()
    return parsed


def verify_stripe_signature(payload: bytes, signature_header: str | None) -> bool:
    secret = os.getenv("BILLING_WEBHOOK_SECRET", "").strip()
    if not secret:
        return False

    parts = _normalize_signature_header(signature_header)
    timestamp_raw = parts.get("t", "")
    candidate_signature = parts.get("v1", "")
    if not timestamp_raw or not candidate_signature:
        return False

    try:
        timestamp = int(timestamp_raw)
    except (TypeError, ValueError):
        return False

    tolerance = int(os.getenv("BILLING_WEBHOOK_TOLERANCE_SECONDS", "300"))
    if abs(int(time.time()) - timestamp) > max(30, tolerance):
        return False

    signed_payload = f"{timestamp}.{payload.decode('utf-8')}".encode("utf-8")
    expected = hmac.new(secret.encode("utf-8"), signed_payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, candidate_signature)


def mark_webhook_event_processed(event_id: str) -> bool:
    normalized_event_id = (event_id or "").strip()
    if not normalized_event_id:
        return False

    key = f"{_IDEMPOTENCY_KEY_PREFIX}:{normalized_event_id}"
    ttl = _event_ttl_seconds()

    try:
        client = _require_redis()
        created = client.set(key, "1", ex=ttl, nx=True)
        return bool(created)
    except Exception:
        now = time.time()
        with _seen_events_lock:
            expires_at = _seen_events_memory.get(normalized_event_id, 0.0)
            if expires_at > now:
                return False
            _seen_events_memory[normalized_event_id] = now + float(ttl)
        return True


def _price_plan_mapping() -> dict[str, str]:
    mapping_raw = os.getenv("BILLING_PRICE_PLAN_MAP", "").strip()
    mapping: dict[str, str] = {}
    for item in mapping_raw.split(","):
        part = item.strip()
        if not part or ":" not in part:
            continue
        left, right = part.split(":", maxsplit=1)
        mapping[left.strip()] = right.strip().lower()
    return mapping


def map_price_id_to_plan(price_id: str | None) -> str | None:
    normalized_price_id = (price_id or "").strip()
    if not normalized_price_id:
        return None
    return _price_plan_mapping().get(normalized_price_id)


def extract_billing_profile_from_event(event_payload: dict[str, Any]) -> dict[str, Any] | None:
    data = event_payload.get("data")
    if not isinstance(data, dict):
        return None
    obj = data.get("object")
    if not isinstance(obj, dict):
        return None

    metadata = obj.get("metadata") if isinstance(obj.get("metadata"), dict) else {}
    tenant_id = str(metadata.get("tenant_id") or obj.get("tenant_id") or "").strip().lower()
    if not tenant_id:
        return None

    customer_id = str(obj.get("customer") or metadata.get("customer_id") or "").strip() or None
    subscription_id = str(obj.get("id") or metadata.get("subscription_id") or "").strip() or None
    status = str(obj.get("status") or metadata.get("status") or "").strip().lower() or None

    price_id = None
    items = obj.get("items") if isinstance(obj.get("items"), dict) else {}
    data_items = items.get("data") if isinstance(items.get("data"), list) else []
    if data_items and isinstance(data_items[0], dict):
        price = data_items[0].get("price") if isinstance(data_items[0].get("price"), dict) else {}
        price_id = str(price.get("id") or "").strip() or None

    billing_plan = str(metadata.get("plan") or obj.get("plan") or "").strip().lower() or None
    if not billing_plan:
        billing_plan = map_price_id_to_plan(price_id)

    return {
        "tenant_id": tenant_id,
        "provider": "stripe",
        "customer_id": customer_id,
        "subscription_id": subscription_id,
        "price_id": price_id,
        "status": status,
        "billing_plan": billing_plan,
    }


def resolve_plan_from_webhook_event(event_payload: dict[str, Any]) -> tuple[str, str] | None:
    profile = extract_billing_profile_from_event(event_payload)
    if profile is None:
        return None
    tenant_id = str(profile.get("tenant_id") or "").strip().lower()
    billing_plan = str(profile.get("billing_plan") or "").strip().lower()
    if not tenant_id or not billing_plan:
        return None
    return tenant_id, billing_plan


def parse_event_payload(raw_payload: bytes) -> dict[str, Any] | None:
    try:
        parsed = json.loads(raw_payload.decode("utf-8"))
    except (TypeError, ValueError):
        return None
    return parsed if isinstance(parsed, dict) else None
