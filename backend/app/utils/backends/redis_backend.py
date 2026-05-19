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
import threading
from typing import Any
from urllib.parse import urlparse

_log = logging.getLogger(__name__)

_KEY_PREFIX = "ameba:storage"


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    return int(raw)


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    return float(raw)


def _default_redis_db() -> int:
    url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    try:
        parsed = urlparse(url)
        path = parsed.path.lstrip("/")
        if not path:
            return 0
        return max(0, int(path.split("/", maxsplit=1)[0]))
    except (TypeError, ValueError):
        return 0


def _sentinel_nodes_from_env() -> list[tuple[str, int]]:
    raw_nodes = os.getenv("REDIS_SENTINEL_NODES", "").strip()
    nodes: list[tuple[str, int]] = []
    for raw_node in raw_nodes.split(","):
        node = raw_node.strip()
        if not node:
            continue
        host, separator, port_text = node.rpartition(":")
        if not separator or not host.strip() or not port_text.strip():
            raise ValueError(
                "REDIS_SENTINEL_NODES debe usar formato host:port, separado por comas"
            )
        nodes.append((host.strip(), int(port_text.strip())))
    if not nodes:
        raise ValueError("REDIS_SENTINEL_NODES no contiene nodos validos")
    return nodes


def _direct_client_from_env(redis_module: Any) -> tuple[Any, str]:
    url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    connect_timeout = _env_float("REDIS_SOCKET_CONNECT_TIMEOUT_SECONDS", 5.0)
    socket_timeout = _env_float("REDIS_SOCKET_TIMEOUT_SECONDS", 5.0)
    client = redis_module.from_url(
        url,
        decode_responses=True,
        socket_connect_timeout=connect_timeout,
        socket_timeout=socket_timeout,
    )
    return client, url


def _sentinel_client_from_env(redis_module: Any) -> tuple[Any, str]:
    master_name = os.getenv("REDIS_SENTINEL_MASTER_NAME", "").strip()
    raw_nodes = os.getenv("REDIS_SENTINEL_NODES", "").strip()
    if not master_name or not raw_nodes:
        raise ValueError(
            "REDIS_SENTINEL_MASTER_NAME y REDIS_SENTINEL_NODES deben definirse juntos"
        )

    connect_timeout = _env_float("REDIS_SOCKET_CONNECT_TIMEOUT_SECONDS", 5.0)
    socket_timeout = _env_float("REDIS_SOCKET_TIMEOUT_SECONDS", 5.0)
    db = _env_int("REDIS_SENTINEL_DB", _default_redis_db())
    username = os.getenv("REDIS_USERNAME", "").strip() or None
    password = os.getenv("REDIS_PASSWORD", "").strip() or None
    sentinel_username = os.getenv("REDIS_SENTINEL_USERNAME", "").strip() or None
    sentinel_password = os.getenv("REDIS_SENTINEL_PASSWORD", "").strip() or None

    sentinel_kwargs: dict[str, Any] = {
        "socket_connect_timeout": connect_timeout,
        "socket_timeout": socket_timeout,
    }
    if sentinel_username:
        sentinel_kwargs["username"] = sentinel_username
    if sentinel_password:
        sentinel_kwargs["password"] = sentinel_password

    client_kwargs: dict[str, Any] = {
        "db": db,
        "decode_responses": True,
        "socket_connect_timeout": connect_timeout,
        "socket_timeout": socket_timeout,
    }
    if username:
        client_kwargs["username"] = username
    if password:
        client_kwargs["password"] = password

    nodes = _sentinel_nodes_from_env()
    sentinel = redis_module.sentinel.Sentinel(nodes, sentinel_kwargs=sentinel_kwargs)
    client = sentinel.master_for(master_name, **client_kwargs)
    node_list = ",".join(f"{host}:{port}" for host, port in nodes)
    return client, f"sentinel:{master_name} via {node_list}"


class RedisStorageBackend:
    """Thread-safe StorageBackend sobre Redis.

    Formato de clave: ameba:storage:{kind}:{record_id}
    Cada registro se serializa como JSON con SETEX (TTL opcional).
    En caso de error de red, las operaciones se degradan silenciosamente
    (log + return None) para no interrumpir la respuesta al usuario.
    """

    def __init__(
        self,
        client: Any,
        ttl_seconds: int = 86400,
        *,
        client_factory: Any | None = None,
        target_description: str = "redis",
    ) -> None:
        self._client = client
        self._ttl = ttl_seconds
        self._client_factory = client_factory
        self._target_description = target_description
        self._client_lock = threading.Lock()

    @classmethod
    def from_env(cls) -> "RedisStorageBackend":
        import redis  # type: ignore[import-untyped]

        ttl = int(os.getenv("STORAGE_REDIS_TTL_SECONDS", "86400"))
        master_name = os.getenv("REDIS_SENTINEL_MASTER_NAME", "").strip()
        raw_nodes = os.getenv("REDIS_SENTINEL_NODES", "").strip()
        if master_name or raw_nodes:
            factory = lambda: _sentinel_client_from_env(redis)
        else:
            factory = lambda: _direct_client_from_env(redis)
        client, target = factory()
        client.ping()
        _log.info("STORAGE: Redis backend conectado a %s (TTL=%ds)", target, ttl)
        return cls(
            client=client,
            ttl_seconds=ttl,
            client_factory=factory,
            target_description=target,
        )

    def _should_refresh_connection(self, exc: Exception) -> bool:
        message = str(exc).lower()
        exc_name = exc.__class__.__name__.lower()
        return (
            "read only replica" in message
            or "readonly" in message
            or exc_name in {
                "readonlyerror",
                "connectionerror",
                "timeouterror",
                "masternotfounderror",
                "slavenotfounderror",
            }
        )

    def _reconnect_client(self) -> bool:
        if self._client_factory is None:
            return False

        with self._client_lock:
            try:
                self._client.close()
            except Exception:
                pass

            client, target = self._client_factory()
            client.ping()
            self._client = client
            self._target_description = target

        _log.info("STORAGE: Redis backend reconectado a %s", self._target_description)
        return True

    # ── protocol ──────────────────────────────────────────────────────────

    def store_record(self, kind: str, record_id: str, record: dict[str, Any]) -> None:
        key = f"{_KEY_PREFIX}:{kind}:{record_id}"
        payload = json.dumps(record)
        try:
            if self._ttl > 0:
                self._client.setex(key, self._ttl, payload)
            else:
                self._client.set(key, payload)
        except Exception as exc:
            if self._should_refresh_connection(exc):
                try:
                    if self._reconnect_client():
                        if self._ttl > 0:
                            self._client.setex(key, self._ttl, payload)
                        else:
                            self._client.set(key, payload)
                        return
                except Exception as retry_exc:
                    exc = retry_exc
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
            if self._should_refresh_connection(exc):
                try:
                    if self._reconnect_client():
                        data = self._client.get(key)
                        if data is None:
                            return None
                        return json.loads(data)
                except Exception as retry_exc:
                    exc = retry_exc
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
            if self._should_refresh_connection(exc):
                try:
                    if self._reconnect_client():
                        cursor = 0
                        while True:
                            cursor, keys = self._client.scan(cursor, match=pattern, count=200)
                            if keys:
                                self._client.delete(*keys)
                            if cursor == 0:
                                return
                except Exception as retry_exc:
                    exc = retry_exc
            _log.error("STORAGE Redis: clear_storage falló (pattern=%s): %s", pattern, exc)

    def shutdown(self) -> None:
        try:
            self._client.close()
        except Exception:
            pass
