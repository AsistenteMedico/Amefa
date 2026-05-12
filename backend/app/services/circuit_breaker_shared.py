"""
Shared circuit breaker state across Gunicorn worker processes.

Uses file-based state with fcntl locking (Linux/Docker) or fallback (Windows).
This ensures that when one worker opens the circuit breaker, all workers respect it.
"""

import json
import logging
import os
import threading
import tempfile
from pathlib import Path
from typing import Any
from datetime import datetime, timedelta

try:
    import fcntl
    HAS_FCNTL = True
except ImportError:
    HAS_FCNTL = False

_log = logging.getLogger(__name__)

# Module-level lock for local thread safety
_local_lock = threading.Lock()

# Shared state file location
_STATE_FILE = Path(tempfile.gettempdir()) / "ameba_circuit_breaker.json"


def _acquire_file_lock(f):
    """Acquire an exclusive file lock (fcntl on Unix, no-op on Windows)."""
    if HAS_FCNTL:
        try:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (IOError, OSError):
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)


def _release_file_lock(f):
    """Release file lock (fcntl on Unix, no-op on Windows)."""
    if HAS_FCNTL:
        try:
            fcntl.flock(f.fileno(), fcntl.LOCK_UN)
        except (IOError, OSError):
            pass


def _read_state() -> dict[str, Any]:
    """Read circuit breaker state from disk file (all workers see same state)."""
    try:
        with open(_STATE_FILE, "r") as f:
            _acquire_file_lock(f)
            try:
                data = json.load(f)
                return {
                    "failure_count": data.get("failure_count", 0),
                    "open_until": data.get("open_until", None),
                }
            finally:
                _release_file_lock(f)
    except (FileNotFoundError, json.JSONDecodeError, OSError) as exc:
        _log.debug("Circuit breaker state file not found or corrupted: %s", exc)
        return {"failure_count": 0, "open_until": None}


def _write_state(state: dict[str, Any]) -> None:
    """Write circuit breaker state to disk file."""
    try:
        _STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(_STATE_FILE, "w") as f:
            _acquire_file_lock(f)
            try:
                json.dump(state, f)
            finally:
                _release_file_lock(f)
    except (OSError, IOError) as exc:
        _log.warning("Circuit breaker: failed to write state: %s", exc)


def is_open(service_name: str = "llm") -> bool:
    """Check if circuit breaker is open (visible across all workers)."""
    with _local_lock:
        state = _read_state()
        open_until = state.get("open_until")
        if not open_until:
            return False
        
        now = datetime.utcnow().isoformat()
        is_currently_open = now < open_until
        
        if not is_currently_open:
            state["open_until"] = None
            state["failure_count"] = 0
            _write_state(state)
        
        return is_currently_open


def on_failure(
    service_name: str = "llm",
    threshold: int = 5,
    cooldown_seconds: int = 20,
) -> bool:
    """
    Record a failure. Returns True if circuit breaker should open.
    Visible across all workers.
    """
    with _local_lock:
        state = _read_state()
        state["failure_count"] = state.get("failure_count", 0) + 1
        
        if state["failure_count"] >= threshold:
            open_until = (datetime.utcnow() + timedelta(seconds=cooldown_seconds)).isoformat()
            state["open_until"] = open_until
            state["failure_count"] = 0
            _write_state(state)
            _log.warning(
                "Circuit breaker OPENED service=%s cooldown=%s until=%s",
                service_name,
                cooldown_seconds,
                open_until,
            )
            return True
        
        _write_state(state)
        return False


def on_success(service_name: str = "llm") -> None:
    """Reset circuit breaker on success (visible across all workers)."""
    with _local_lock:
        state = _read_state()
        if state.get("failure_count", 0) > 0 or state.get("open_until"):
            state["failure_count"] = 0
            state["open_until"] = None
            _write_state(state)
            _log.info("Circuit breaker CLOSED service=%s", service_name)


def reset(service_name: str = "llm") -> None:
    """Force reset circuit breaker (useful for admin operations)."""
    with _local_lock:
        state = {"failure_count": 0, "open_until": None}
        _write_state(state)
        _log.info("Circuit breaker RESET service=%s", service_name)
