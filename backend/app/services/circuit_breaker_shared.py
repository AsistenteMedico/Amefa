"""
Shared circuit breaker state across Gunicorn worker processes.

Uses file-based state with fcntl locking (Linux/Docker) or fallback (Windows).
This ensures that when one worker opens the circuit breaker, all workers respect it.
"""

import json
import logging
import os
import re
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

try:
    import fcntl
    HAS_FCNTL = True
except ImportError:
    HAS_FCNTL = False

_log = logging.getLogger(__name__)

# Module-level lock for local thread safety
_local_lock = threading.Lock()

# Per-service shared state files + short-lived cache to avoid disk I/O on every request.
_STATE_DIR = Path(tempfile.gettempdir())
_STATE_CACHE: dict[str, dict[str, Any]] = {}
_STATE_CACHE_TS: dict[str, float] = {}


def _safe_service_name(service_name: str) -> str:
    normalized = re.sub(r"[^a-zA-Z0-9_.-]+", "_", (service_name or "default"))
    return normalized.strip("._") or "default"


def _state_file_for(service_name: str) -> Path:
    safe = _safe_service_name(service_name)
    return _STATE_DIR / f"ameba_circuit_breaker_{safe}.json"


def _cache_ttl_seconds() -> float:
    try:
        value = float(os.getenv("AI_CIRCUIT_BREAKER_STATE_CACHE_SECONDS", "0.25"))
    except (TypeError, ValueError):
        value = 0.25
    return max(0.0, min(value, 5.0))


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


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


def _read_state(service_name: str) -> dict[str, Any]:
    """Read circuit breaker state from disk file (all workers see same state)."""
    now = time.monotonic()
    ttl = _cache_ttl_seconds()
    cached = _STATE_CACHE.get(service_name)
    cached_at = _STATE_CACHE_TS.get(service_name, 0.0)
    if cached is not None and now - cached_at <= ttl:
        return dict(cached)

    state_file = _state_file_for(service_name)
    try:
        with open(state_file, "r") as f:
            _acquire_file_lock(f)
            try:
                data = json.load(f)
                state = {
                    "failure_count": data.get("failure_count", 0),
                    "open_until": data.get("open_until", None),
                }
                _STATE_CACHE[service_name] = dict(state)
                _STATE_CACHE_TS[service_name] = now
                return state
            finally:
                _release_file_lock(f)
    except (FileNotFoundError, json.JSONDecodeError, OSError) as exc:
        _log.debug("Circuit breaker state file not found or corrupted: %s", exc)
        state = {"failure_count": 0, "open_until": None}
        _STATE_CACHE[service_name] = dict(state)
        _STATE_CACHE_TS[service_name] = now
        return state


def _write_state(service_name: str, state: dict[str, Any]) -> None:
    """Write circuit breaker state to disk file."""
    state_file = _state_file_for(service_name)
    try:
        state_file.parent.mkdir(parents=True, exist_ok=True)
        with open(state_file, "w") as f:
            _acquire_file_lock(f)
            try:
                json.dump(state, f)
            finally:
                _release_file_lock(f)
        _STATE_CACHE[service_name] = dict(state)
        _STATE_CACHE_TS[service_name] = time.monotonic()
    except (OSError, IOError) as exc:
        _log.warning("Circuit breaker: failed to write state: %s", exc)


def is_open(service_name: str = "llm") -> bool:
    """Check if circuit breaker is open (visible across all workers)."""
    with _local_lock:
        state = _read_state(service_name)
        open_until = state.get("open_until")
        if not open_until:
            return False

        try:
            is_currently_open = _utc_now() < _parse_timestamp(open_until)
        except ValueError:
            is_currently_open = False
        
        if not is_currently_open:
            state["open_until"] = None
            state["failure_count"] = 0
            _write_state(service_name, state)
        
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
        state = _read_state(service_name)
        state["failure_count"] = state.get("failure_count", 0) + 1
        
        if state["failure_count"] >= threshold:
            open_until = (_utc_now() + timedelta(seconds=cooldown_seconds)).isoformat()
            state["open_until"] = open_until
            state["failure_count"] = 0
            _write_state(service_name, state)
            _log.warning(
                "Circuit breaker OPENED service=%s cooldown=%s until=%s",
                service_name,
                cooldown_seconds,
                open_until,
            )
            return True
        
        _write_state(service_name, state)
        return False


def on_success(service_name: str = "llm") -> None:
    """Reset circuit breaker on success (visible across all workers)."""
    with _local_lock:
        state = _read_state(service_name)
        if state.get("failure_count", 0) > 0 or state.get("open_until"):
            state["failure_count"] = 0
            state["open_until"] = None
            _write_state(service_name, state)
            _log.info("Circuit breaker CLOSED service=%s", service_name)


def reset(service_name: str = "llm") -> None:
    """Force reset circuit breaker (useful for admin operations)."""
    with _local_lock:
        state = {"failure_count": 0, "open_until": None}
        _write_state(service_name, state)
        _log.info("Circuit breaker RESET service=%s", service_name)
