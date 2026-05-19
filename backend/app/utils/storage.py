"""Storage helpers and backend facade for consult persistence."""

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
    """Return the base directory used for optional JSON persistence."""
    return Path(os.getenv("STORAGE_DIR", "/tmp/healthcare_storage"))


def _max_records_per_kind() -> int:
    """Return the bounded in-memory retention limit per record kind."""
    try:
        value = int(os.getenv("STORAGE_MAX_RECORDS_PER_KIND", "1000"))
    except ValueError:
        value = 1000
    return max(10, min(value, 200000))


class StorageBackend(Protocol):
    """Common interface implemented by storage backends."""

    def store_record(self, kind: str, record_id: str, record: dict[str, Any]) -> None:
        """Persist a record for later retrieval."""
        ...

    def get_record(self, kind: str, record_id: str) -> dict[str, Any] | None:
        """Return a previously stored record if it exists."""
        ...

    def clear_storage(self, kind: str | None = None) -> None:
        """Remove records for one kind or for all kinds."""
        ...

    def shutdown(self) -> None:
        """Release any resources owned by the backend."""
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
        """Evict oldest records for a kind while the caller holds the lock."""
        max_records = _max_records_per_kind()
        kind_map = self._store.setdefault(kind, OrderedDict())
        while len(kind_map) > max_records:
            kind_map.popitem(last=False)

    def store_record(self, kind: str, record_id: str, record: dict[str, Any]) -> None:
        """Store a record in memory and persist it asynchronously when enabled."""
        with self._lock:
            kind_map = self._store.setdefault(kind, OrderedDict())
            kind_map[record_id] = record
            kind_map.move_to_end(record_id)
            self._trim_kind_locked(kind)
        if os.getenv("STORAGE_PERSIST", "false").lower() == "true":
            self._persist_executor.submit(self._persist, kind, record_id, record)

    def get_record(self, kind: str, record_id: str) -> dict[str, Any] | None:
        """Fetch a record from the in-memory store."""
        with self._lock:
            return self._store.get(kind, {}).get(record_id)

    def clear_storage(self, kind: str | None = None) -> None:
        """Clear one logical record bucket or the full in-memory store."""
        with self._lock:
            if kind is None:
                for current_kind in list(self._store.keys()):
                    self._store[current_kind].clear()
                return
            self._store.setdefault(kind, OrderedDict()).clear()

    def _persist(self, kind: str, record_id: str, record: dict[str, Any]) -> None:
        """Write one record to disk when persistence is enabled."""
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
        """Stop the async persistence executor gracefully."""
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
    """Facade for storing a record through the active backend."""
    _storage_backend.store_record(kind, record_id, record)


def get_record(kind: str, record_id: str) -> dict[str, Any] | None:
    """Facade for retrieving a record through the active backend."""
    return _storage_backend.get_record(kind, record_id)


def clear_storage(kind: str | None = None) -> None:
    """Facade for clearing one kind or all records in the active backend."""
    _storage_backend.clear_storage(kind)


def get_storage_backend() -> StorageBackend:
    """Return the currently active storage backend instance."""
    return _storage_backend


def set_storage_backend(backend: StorageBackend) -> None:
    """Replace the active storage backend, typically in tests or startup wiring."""
    global _storage_backend
    _storage_backend = backend


@atexit.register
def _shutdown_storage_executor() -> None:
    """Ensure backend resources are released during interpreter shutdown."""
    _storage_backend.shutdown()
