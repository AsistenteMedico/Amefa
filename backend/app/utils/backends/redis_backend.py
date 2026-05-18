"""Redis-backed StorageBackend para Ameba backend.

Activar con variable de entorno: STORAGE_BACKEND=redis
Configurar con:
  REDIS_URL               (default: redis://localhost:6379/0)
  STORAGE_REDIS_TTL_SECONDS (default: 86400  — 24 h)
"""
from __future__ import annotations

import json
import logging
import os
from typing import Any

_log = logging.getLogger(__name__)

_KEY_PREFIX = "ameba:storage"


class RedisStorageBackend:
    """Thread-safe StorageBackend sobre Redis.

    Formato de clave: ameba:storage:{kind}:{record_id}
    Cada registro se serializa como JSON con SETEX (TTL opcional).
    En caso de error de red, las operaciones se degradan silenciosamente
    (log + return None) para no interrumpir la respuesta al usuario.
    """

    def __init__(self, client: Any, ttl_seconds: int = 86400) -> None:
        self._client = client
        self._ttl = ttl_seconds

    @classmethod
    def from_env(cls) -> "RedisStorageBackend":
        import redis  # type: ignore[import-untyped]

        url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
        ttl = int(os.getenv("STORAGE_REDIS_TTL_SECONDS", "86400"))
        client = redis.from_url(
            url,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5,
        )
        client.ping()
        _log.info("STORAGE: Redis backend conectado a %s (TTL=%ds)", url, ttl)
        return cls(client=client, ttl_seconds=ttl)

    # ── protocol ──────────────────────────────────────────────────────────

    def store_record(self, kind: str, record_id: str, record: dict[str, Any]) -> None:
        key = f"{_KEY_PREFIX}:{kind}:{record_id}"
        try:
            payload = json.dumps(record)
            if self._ttl > 0:
                self._client.setex(key, self._ttl, payload)
            else:
                self._client.set(key, payload)
        except Exception as exc:
            _log.error(
                "STORAGE Redis: store_record falló para %s/%s: %s",
                kind,
                record_id,
                exc,
            )

    def get_record(self, kind: str, record_id: str) -> dict[str, Any] | None:
        key = f"{_KEY_PREFIX}:{kind}:{record_id}"
        try:
            data = self._client.get(key)
            if data is None:
                return None
            return json.loads(data)
        except Exception as exc:
            _log.error(
                "STORAGE Redis: get_record falló para %s/%s: %s",
                kind,
                record_id,
                exc,
            )
            return None

    def clear_storage(self, kind: str | None = None) -> None:
        pattern = f"{_KEY_PREFIX}:{kind}:*" if kind else f"{_KEY_PREFIX}:*"
        try:
            cursor = 0
            while True:
                cursor, keys = self._client.scan(cursor, match=pattern, count=200)
                if keys:
                    self._client.delete(*keys)
                if cursor == 0:
                    break
        except Exception as exc:
            _log.error("STORAGE Redis: clear_storage falló (pattern=%s): %s", pattern, exc)

    def shutdown(self) -> None:
        try:
            self._client.close()
        except Exception:
            pass
