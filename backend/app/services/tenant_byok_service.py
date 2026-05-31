from __future__ import annotations

import base64
import hashlib
import json
import os
import threading
import time
from collections.abc import Callable
from contextlib import contextmanager
from typing import Any

from cryptography.fernet import Fernet

from backend.app.services.llm_service import llm_settings_override
from backend.app.services.tenant_feature_flags import is_tenant_feature_enabled

_BYOK_KEY_PREFIX = "ameba:tenant:byok"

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
    return f"{_BYOK_KEY_PREFIX}:{tenant_id}"


def _now_epoch() -> int:
    return int(time.time())


def _master_key_bytes() -> bytes:
    raw_secret = os.getenv("TENANT_BYOK_MASTER_KEY", "").strip()
    if not raw_secret:
        raise RuntimeError("TENANT_BYOK_MASTER_KEY is required for tenant BYOK")
    digest = hashlib.sha256(raw_secret.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def _fernet() -> Fernet:
    return Fernet(_master_key_bytes())


def _encrypt_secret(secret: str) -> str:
    return _fernet().encrypt(secret.encode("utf-8")).decode("utf-8")


def _decrypt_secret(token: str) -> str:
    return _fernet().decrypt(token.encode("utf-8")).decode("utf-8")


def _sanitize_provider(provider: str | None) -> str:
    normalized = (provider or "openai_compatible").strip().lower()
    if normalized not in {"openai_compatible", "gemini", "ollama"}:
        raise ValueError("Unsupported BYOK provider")
    return normalized


def _mask_api_key(last4: str | None) -> str | None:
    suffix = (last4 or "").strip()
    if not suffix:
        return None
    return f"****{suffix}"


def _raw_profile(tenant_id: str) -> dict[str, Any] | None:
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


def get_tenant_byok_metadata(tenant_id: str) -> dict[str, Any] | None:
    profile = _raw_profile(tenant_id)
    if profile is None:
        return None
    return {
        "tenant_id": str(profile.get("tenant_id") or _normalize_tenant_id(tenant_id)),
        "provider": str(profile.get("provider") or "").strip().lower() or None,
        "configured": True,
        "api_key_hint": _mask_api_key(str(profile.get("api_key_last4") or "")),
        "updated_at": int(profile.get("updated_at") or 0),
    }


def set_tenant_llm_api_key(tenant_id: str, *, provider: str, api_key: str) -> dict[str, Any]:
    normalized_tenant_id = _normalize_tenant_id(tenant_id)
    normalized_provider = _sanitize_provider(provider)
    normalized_api_key = (api_key or "").strip()
    if len(normalized_api_key) < 8:
        raise ValueError("BYOK api_key is too short")

    profile = {
        "tenant_id": normalized_tenant_id,
        "provider": normalized_provider,
        "encrypted_api_key": _encrypt_secret(normalized_api_key),
        "api_key_last4": normalized_api_key[-4:],
        "updated_at": _now_epoch(),
    }

    try:
        client = _require_redis()
        client.set(_profile_key(normalized_tenant_id), json.dumps(profile, ensure_ascii=False))
    except Exception:
        with _memory_lock:
            _memory_profiles[normalized_tenant_id] = dict(profile)

    metadata = get_tenant_byok_metadata(normalized_tenant_id)
    if metadata is None:
        raise RuntimeError("Tenant BYOK metadata unavailable after write")
    return metadata


def clear_tenant_llm_api_key(tenant_id: str) -> bool:
    normalized_tenant_id = _normalize_tenant_id(tenant_id)
    removed = False
    try:
        client = _require_redis()
        removed = bool(client.delete(_profile_key(normalized_tenant_id)))
    except Exception:
        with _memory_lock:
            removed = _memory_profiles.pop(normalized_tenant_id, None) is not None
    return removed


def get_tenant_llm_api_key(tenant_id: str, *, provider: str | None = None) -> str | None:
    profile = _raw_profile(tenant_id)
    if profile is None:
        return None

    expected_provider = _sanitize_provider(provider) if provider else None
    actual_provider = str(profile.get("provider") or "").strip().lower()
    if expected_provider and actual_provider and expected_provider != actual_provider:
        return None

    encrypted_api_key = str(profile.get("encrypted_api_key") or "").strip()
    if not encrypted_api_key:
        return None
    return _decrypt_secret(encrypted_api_key)


def tenant_byok_enabled(tenant_id: str) -> bool:
    normalized_tenant_id = _normalize_tenant_id(tenant_id)
    return is_tenant_feature_enabled(normalized_tenant_id, "byok", default=False)


def wrap_tenant_llm_generator(
    llm_generator: Callable[..., dict[str, object]],
    tenant_id: str | None,
    *,
    provider: str,
) -> Callable[..., dict[str, object]]:
    normalized_tenant_id = _normalize_tenant_id(tenant_id)
    if not tenant_byok_enabled(normalized_tenant_id):
        return llm_generator

    api_key = get_tenant_llm_api_key(normalized_tenant_id, provider=provider)
    if not api_key:
        return llm_generator

    def _wrapped(**kwargs) -> dict[str, object]:
        with llm_settings_override(api_key=api_key, cache_scope=f"tenant:{normalized_tenant_id}"):
            return llm_generator(**kwargs)

    return _wrapped


@contextmanager
def tenant_llm_override(tenant_id: str | None, *, provider: str):
    normalized_tenant_id = _normalize_tenant_id(tenant_id)
    if not tenant_byok_enabled(normalized_tenant_id):
        yield
        return

    api_key = get_tenant_llm_api_key(normalized_tenant_id, provider=provider)
    if not api_key:
        yield
        return

    with llm_settings_override(api_key=api_key, cache_scope=f"tenant:{normalized_tenant_id}"):
        yield