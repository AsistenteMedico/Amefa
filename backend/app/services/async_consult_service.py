from __future__ import annotations

import hashlib
import hmac
import json
import os
import threading
import time
import uuid
from typing import Any
from urllib.parse import urlencode

_QUEUE_KEY_PREFIX = "ameba:consult:async"
_SUPPORTED_MODALITIES = frozenset({"text", "audio", "image"})
_JOB_KEY_PREFIX = "ameba:consult:async:job"
_RESULT_KEY_PREFIX = "ameba:consult:async:result"
_DEFAULT_TENANT_ID = "global"
_JOB_TENANT_KEY_PREFIX = "ameba:consult:async:job-tenant"

_redis_client: Any | None = None
_redis_lock = threading.Lock()


def _now_epoch() -> int:
    return int(time.time())


def _job_ttl_seconds() -> int:
    raw = os.getenv("ASYNC_CONSULT_JOB_TTL_SECONDS", "86400")
    try:
        value = int(raw)
    except (TypeError, ValueError):
        value = 86400
    return max(300, min(value, 7 * 24 * 3600))


def _result_ttl_seconds() -> int:
    raw = os.getenv("ASYNC_CONSULT_RESULT_TTL_SECONDS", "86400")
    try:
        value = int(raw)
    except (TypeError, ValueError):
        value = 86400
    return max(300, min(value, 7 * 24 * 3600))


def _tenant_index_ttl_seconds() -> int:
    return max(_job_ttl_seconds(), _result_ttl_seconds())


def _result_url_ttl_seconds() -> int:
    raw = os.getenv("ASYNC_CONSULT_RESULT_URL_TTL_SECONDS", "300")
    try:
        value = int(raw)
    except (TypeError, ValueError):
        value = 300
    return max(30, min(value, 3600))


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
            socket_connect_timeout=5,
            socket_timeout=5,
        )
        client.ping()
        _redis_client = client
        return _redis_client


def _normalize_tenant_id(tenant_id: str | None) -> str:
    normalized = (tenant_id or "").strip().lower()
    return normalized or _DEFAULT_TENANT_ID


def _job_tenant_key(job_id: str) -> str:
    return f"{_JOB_TENANT_KEY_PREFIX}:{job_id}"


def _job_key(job_id: str, tenant_id: str) -> str:
    return f"{_JOB_KEY_PREFIX}:{tenant_id}:{job_id}"


def _legacy_job_key(job_id: str) -> str:
    return f"{_JOB_KEY_PREFIX}:{job_id}"


def _result_key(job_id: str, tenant_id: str) -> str:
    return f"{_RESULT_KEY_PREFIX}:{tenant_id}:{job_id}"


def _legacy_result_key(job_id: str) -> str:
    return f"{_RESULT_KEY_PREFIX}:{job_id}"


def _queue_key(modality: str) -> str:
    normalized = (modality or "").strip().lower()
    if normalized not in _SUPPORTED_MODALITIES:
        raise ValueError(f"Unsupported async modality: {modality}")
    return f"{_QUEUE_KEY_PREFIX}:{normalized}:queue"


def _job_public_view(job: dict[str, Any]) -> dict[str, Any]:
    return {
        "job_id": str(job.get("job_id", "")),
        "tenant_id": _normalize_tenant_id(str(job.get("tenant_id", _DEFAULT_TENANT_ID))),
        "status": str(job.get("status", "queued")),
        "stage": str(job.get("stage", "queued")),
        "progress": int(job.get("progress", 0)),
        "created_at": int(job.get("created_at", _now_epoch())),
        "updated_at": int(job.get("updated_at", _now_epoch())),
        "error": str(job.get("error", "")) if job.get("error") else None,
        "result_ready": bool(job.get("result_ready", False)),
    }


def _resolve_job_tenant_id(client: Any, job_id: str) -> str:
    raw = client.get(_job_tenant_key(job_id))
    if not raw:
        return _DEFAULT_TENANT_ID
    return _normalize_tenant_id(str(raw))


def _load_job(job_id: str) -> dict[str, Any] | None:
    client = _require_redis()
    tenant_id = _resolve_job_tenant_id(client, job_id)
    raw = client.get(_job_key(job_id, tenant_id))
    if not raw:
        raw = client.get(_legacy_job_key(job_id))
    if not raw:
        return None
    loaded = json.loads(raw)
    if not isinstance(loaded, dict):
        return None
    loaded["tenant_id"] = _normalize_tenant_id(str(loaded.get("tenant_id", tenant_id)))
    return loaded


def _save_job(job: dict[str, Any]) -> None:
    client = _require_redis()
    job_id = str(job.get("job_id", ""))
    if not job_id:
        raise ValueError("job_id is required")
    tenant_id = _normalize_tenant_id(str(job.get("tenant_id", _DEFAULT_TENANT_ID)))
    job["tenant_id"] = tenant_id
    job["updated_at"] = _now_epoch()
    client.setex(_job_key(job_id, tenant_id), _job_ttl_seconds(), json.dumps(job, ensure_ascii=False))
    client.setex(_job_tenant_key(job_id), _tenant_index_ttl_seconds(), tenant_id)


def enqueue_job(modality: str, payload: dict[str, Any]) -> str:
    client = _require_redis()
    now = _now_epoch()
    job_id = str(uuid.uuid4())
    queue_modality = (modality or "").strip().lower()
    tenant_id = _normalize_tenant_id(str(payload.get("tenant_id", _DEFAULT_TENANT_ID)))
    job = {
        "job_id": job_id,
        "status": "queued",
        "stage": "queued",
        "progress": 0,
        "created_at": now,
        "updated_at": now,
        "modality": queue_modality,
        "device_id": str(payload.get("device_id", "")).strip(),
        "tenant_id": tenant_id,
        "payload": payload,
        "error": None,
        "result_ready": False,
    }
    client.setex(_job_key(job_id, tenant_id), _job_ttl_seconds(), json.dumps(job, ensure_ascii=False))
    client.setex(_job_tenant_key(job_id), _tenant_index_ttl_seconds(), tenant_id)
    client.lpush(_queue_key(queue_modality), job_id)
    return job_id


def enqueue_text_job(payload: dict[str, Any]) -> str:
    return enqueue_job("text", payload)


def enqueue_audio_job(payload: dict[str, Any]) -> str:
    return enqueue_job("audio", payload)


def enqueue_image_job(payload: dict[str, Any]) -> str:
    return enqueue_job("image", payload)


def get_job(job_id: str) -> dict[str, Any] | None:
    return _load_job(job_id)


def get_public_job(job_id: str) -> dict[str, Any] | None:
    job = _load_job(job_id)
    if job is None:
        return None
    return _job_public_view(job)


def claim_next_job(*, modalities: tuple[str, ...], block_seconds: int = 5) -> dict[str, Any] | None:
    client = _require_redis()
    keys = [_queue_key(item) for item in modalities]
    item = client.brpop(keys, timeout=max(1, int(block_seconds)))
    if not item:
        return None

    _, job_id = item
    job = _load_job(str(job_id))
    if not job:
        return None

    job["status"] = "running"
    job["stage"] = "starting"
    job["progress"] = 5
    job["error"] = None
    _save_job(job)
    return job


def claim_next_text_job(block_seconds: int = 5) -> dict[str, Any] | None:
    return claim_next_job(modalities=("text",), block_seconds=block_seconds)


def mark_job_stage(job_id: str, *, stage: str, progress: int, status: str = "running") -> None:
    job = _load_job(job_id)
    if not job:
        return
    job["status"] = status
    job["stage"] = stage
    job["progress"] = max(0, min(progress, 100))
    _save_job(job)


def fail_job(job_id: str, error_message: str) -> None:
    job = _load_job(job_id)
    if not job:
        return
    job["status"] = "failed"
    job["stage"] = "failed"
    job["progress"] = 100
    job["error"] = error_message.strip()[:500] if error_message else "unknown error"
    job["result_ready"] = False
    _save_job(job)


def complete_text_job(job_id: str, result_payload: dict[str, Any]) -> None:
    client = _require_redis()
    job = _load_job(job_id)
    if not job:
        return
    tenant_id = _normalize_tenant_id(str(job.get("tenant_id", _DEFAULT_TENANT_ID)))
    client.setex(_result_key(job_id, tenant_id), _result_ttl_seconds(), json.dumps(result_payload, ensure_ascii=False))
    client.setex(_job_tenant_key(job_id), _tenant_index_ttl_seconds(), tenant_id)

    job["status"] = "completed"
    job["stage"] = "completed"
    job["progress"] = 100
    job["error"] = None
    job["result_ready"] = True
    _save_job(job)


def get_job_result(job_id: str) -> dict[str, Any] | None:
    client = _require_redis()
    tenant_id = _resolve_job_tenant_id(client, job_id)
    raw = client.get(_result_key(job_id, tenant_id))
    if not raw:
        raw = client.get(_legacy_result_key(job_id))
    if not raw:
        return None
    loaded = json.loads(raw)
    if not isinstance(loaded, dict):
        return None
    return loaded


def _signing_secret() -> bytes:
    # Fallback to JWT secret for easier ops in MVP.
    secret = os.getenv("ASYNC_RESULT_SIGNING_SECRET", "").strip() or os.getenv("JWT_SECRET", "")
    if not secret:
        secret = "dev-only-async-signing-secret"
    return secret.encode("utf-8")


def _sign(job_id: str, exp: int) -> str:
    payload = f"{job_id}:{exp}".encode("utf-8")
    return hmac.new(_signing_secret(), payload, hashlib.sha256).hexdigest()


def build_signed_result_path(job_id: str, ttl_seconds: int | None = None) -> str:
    ttl = _result_url_ttl_seconds() if ttl_seconds is None else max(30, min(ttl_seconds, 3600))
    exp = _now_epoch() + ttl
    sig = _sign(job_id, exp)
    query = urlencode({"exp": exp, "sig": sig})
    return f"/consult/async/jobs/{job_id}/result?{query}"


def verify_signed_result(job_id: str, exp: int, sig: str) -> bool:
    if exp < _now_epoch():
        return False
    expected = _sign(job_id, exp)
    return hmac.compare_digest(expected, sig)
