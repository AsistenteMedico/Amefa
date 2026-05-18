import json
import logging
import os
import threading
import atexit
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from collections import OrderedDict
from typing import Any, Protocol

_log = logging.getLogger(__name__)


def _storage_dir() -> Path:
    return Path(os.getenv("STORAGE_DIR", "/tmp/healthcare_storage"))


def _max_records_per_kind() -> int:
    try:
        value = int(os.getenv("STORAGE_MAX_RECORDS_PER_KIND", "1000"))
    except ValueError:
        value = 1000
    return max(10, min(value, 200000))


class StorageBackend(Protocol):
    def store_record(self, kind: str, record_id: str, record: dict[str, Any]) -> None:
        ...

    def get_record(self, kind: str, record_id: str) -> dict[str, Any] | None:
        ...

    def clear_storage(self, kind: str | None = None) -> None:
        ...

    def shutdown(self) -> None:
        ...


class InMemoryJsonStorage:
    """In-memory storage with optional async JSON persistence."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._store: dict[str, OrderedDict[str, dict[str, Any]]] = {
            "audio": OrderedDict(),
            "image": OrderedDict(),
            "consult": OrderedDict(),
        }
        self._persist_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="storage-persist")

    def _trim_kind_locked(self, kind: str) -> None:
        max_records = _max_records_per_kind()
        kind_map = self._store.setdefault(kind, OrderedDict())
        while len(kind_map) > max_records:
            kind_map.popitem(last=False)

    def store_record(self, kind: str, record_id: str, record: dict[str, Any]) -> None:
        with self._lock:
            kind_map = self._store.setdefault(kind, OrderedDict())
            kind_map[record_id] = record
            kind_map.move_to_end(record_id)
            self._trim_kind_locked(kind)
        if os.getenv("STORAGE_PERSIST", "false").lower() == "true":
            self._persist_executor.submit(self._persist, kind, record_id, record)

    def get_record(self, kind: str, record_id: str) -> dict[str, Any] | None:
        with self._lock:
            return self._store.get(kind, {}).get(record_id)

    def clear_storage(self, kind: str | None = None) -> None:
        with self._lock:
            if kind is None:
                for current_kind in list(self._store.keys()):
                    self._store[current_kind].clear()
                return
            self._store.setdefault(kind, OrderedDict()).clear()

    def _persist(self, kind: str, record_id: str, record: dict[str, Any]) -> None:
        path = _storage_dir() / kind
        try:
            path.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            _log.error(
                "STORAGE: no se pudo crear directorio '%s'. "
                "Comprueba que STORAGE_DIR apunta a un volumen escribible o desactiva "
                "STORAGE_PERSIST=false. Error: %s",
                path,
                exc,
            )
            return
        try:
            (path / f"{record_id}.json").write_text(json.dumps(record), encoding="utf-8")
        except OSError as exc:
            _log.error(
                "STORAGE: no se pudo escribir registro '%s/%s'. "
                "Filesystem posiblemente read-only. Error: %s",
                kind,
                record_id,
                exc,
            )
            return

    def shutdown(self) -> None:
        self._persist_executor.shutdown(wait=True, cancel_futures=False)


def _build_storage_backend() -> StorageBackend:
    """Construye el backend de storage según la variable STORAGE_BACKEND.

    STORAGE_BACKEND=memory  (default) — InMemoryJsonStorage (sin dependencias extra)
    STORAGE_BACKEND=redis           — RedisStorageBackend (requiere redis-py + Redis)

    Si Redis no está disponible en tiempo de inicio, cae silenciosamente a memory.
    """
    backend_type = os.getenv("STORAGE_BACKEND", "memory").lower()
    if backend_type == "redis":
        try:
            from backend.app.utils.backends.redis_backend import RedisStorageBackend
            return RedisStorageBackend.from_env()
        except Exception as exc:
            _log.warning(
                "STORAGE: Redis backend no disponible, usando memoria: %s. "
                "Comprueba REDIS_URL y que el servidor Redis esté activo.",
                exc,
            )
    return InMemoryJsonStorage()


_storage_backend: StorageBackend = _build_storage_backend()


def store_record(kind: str, record_id: str, record: dict[str, Any]) -> None:
    _storage_backend.store_record(kind, record_id, record)


def get_record(kind: str, record_id: str) -> dict[str, Any] | None:
    return _storage_backend.get_record(kind, record_id)


def clear_storage(kind: str | None = None) -> None:
    _storage_backend.clear_storage(kind)


def get_storage_backend() -> StorageBackend:
    return _storage_backend


def set_storage_backend(backend: StorageBackend) -> None:
    global _storage_backend
    _storage_backend = backend


@atexit.register
def _shutdown_storage_executor() -> None:
    _storage_backend.shutdown()
