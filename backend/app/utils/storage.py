import json
import logging
import os
import threading
from pathlib import Path
from typing import Any

_log = logging.getLogger(__name__)

_lock = threading.Lock()
_store: dict[str, dict[str, Any]] = {"audio": {}, "image": {}, "consult": {}}
_STORAGE_DIR = Path(os.getenv("STORAGE_DIR", "/tmp/healthcare_storage"))


def store_record(kind: str, record_id: str, record: dict[str, Any]) -> None:
    with _lock:
        _store.setdefault(kind, {})[record_id] = record
    if os.getenv("STORAGE_PERSIST", "false").lower() == "true":
        threading.Thread(target=_persist, args=(kind, record_id, record), daemon=True).start()


def get_record(kind: str, record_id: str) -> dict[str, Any] | None:
    with _lock:
        return _store.get(kind, {}).get(record_id)


def _persist(kind: str, record_id: str, record: dict[str, Any]) -> None:
    path = _STORAGE_DIR / kind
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
