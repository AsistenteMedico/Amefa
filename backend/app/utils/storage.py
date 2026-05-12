import json
import logging
import os
import threading
import atexit
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from collections import deque
from typing import Any

_log = logging.getLogger(__name__)

_lock = threading.Lock()
_store: dict[str, dict[str, Any]] = {"audio": {}, "image": {}, "consult": {}}
_order: dict[str, deque[str]] = {"audio": deque(), "image": deque(), "consult": deque()}
_persist_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="storage-persist")


def _storage_dir() -> Path:
    return Path(os.getenv("STORAGE_DIR", "/tmp/healthcare_storage"))


def _max_records_per_kind() -> int:
    try:
        value = int(os.getenv("STORAGE_MAX_RECORDS_PER_KIND", "1000"))
    except ValueError:
        value = 1000
    return max(10, min(value, 200000))


def _trim_kind_locked(kind: str) -> None:
    max_records = _max_records_per_kind()
    kind_map = _store.setdefault(kind, {})
    kind_order = _order.setdefault(kind, deque())
    while len(kind_order) > max_records:
        oldest_id = kind_order.popleft()
        kind_map.pop(oldest_id, None)


def store_record(kind: str, record_id: str, record: dict[str, Any]) -> None:
    with _lock:
        kind_map = _store.setdefault(kind, {})
        kind_order = _order.setdefault(kind, deque())
        if record_id in kind_map:
            try:
                kind_order.remove(record_id)
            except ValueError:
                pass
        kind_map[record_id] = record
        kind_order.append(record_id)
        _trim_kind_locked(kind)
    if os.getenv("STORAGE_PERSIST", "false").lower() == "true":
        _persist_executor.submit(_persist, kind, record_id, record)


def get_record(kind: str, record_id: str) -> dict[str, Any] | None:
    with _lock:
        return _store.get(kind, {}).get(record_id)


def _persist(kind: str, record_id: str, record: dict[str, Any]) -> None:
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


@atexit.register
def _shutdown_storage_executor() -> None:
    _persist_executor.shutdown(wait=True, cancel_futures=False)
