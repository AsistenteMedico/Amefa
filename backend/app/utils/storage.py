import json
import os
import threading
from pathlib import Path
from typing import Any

_lock = threading.Lock()
_store: dict[str, dict[str, Any]] = {"audio": {}, "image": {}, "consult": {}}
_STORAGE_DIR = Path(os.getenv("STORAGE_DIR", "/tmp/healthcare_storage"))


def store_record(kind: str, record_id: str, record: dict[str, Any]) -> None:
    with _lock:
        _store.setdefault(kind, {})[record_id] = record
    if os.getenv("STORAGE_PERSIST", "false").lower() == "true":
        _persist(kind, record_id, record)


def get_record(kind: str, record_id: str) -> dict[str, Any] | None:
    with _lock:
        return _store.get(kind, {}).get(record_id)


def _persist(kind: str, record_id: str, record: dict[str, Any]) -> None:
    path = _STORAGE_DIR / kind
    path.mkdir(parents=True, exist_ok=True)
    (path / f"{record_id}.json").write_text(json.dumps(record))
