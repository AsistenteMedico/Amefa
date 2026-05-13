"""
tts_service.py — Síntesis de voz (Text-to-Speech) mediante Kokoro-FastAPI.

Requiere el contenedor `tts` levantado con profile `--profile tts`.
Si AI_TTS_ENABLED != "true" o el servicio no está disponible, devuelve
bytes vacíos y el endpoint lo manejará con 503.
"""
from __future__ import annotations

import logging
import os
import threading
import time

import httpx

try:
    from backend.observability.metrics import AI_RETRY_COUNTER as _AI_RETRY_COUNTER
except Exception:  # pragma: no cover
    try:
        from observability.metrics import AI_RETRY_COUNTER as _AI_RETRY_COUNTER
    except Exception:  # pragma: no cover
        _AI_RETRY_COUNTER = None  # type: ignore[assignment]

try:
    from backend.observability.metrics import inc_ai_circuit_breaker_event as _inc_ai_circuit_breaker_event
except Exception:  # pragma: no cover
    try:
        from observability.metrics import inc_ai_circuit_breaker_event as _inc_ai_circuit_breaker_event
    except Exception:  # pragma: no cover
        _inc_ai_circuit_breaker_event = None  # type: ignore[assignment]


_log = logging.getLogger(__name__)
_tts_client: httpx.Client | None = None
_tts_client_timeout: float | None = None
_tts_client_lock = threading.Lock()
_tts_breaker_lock = threading.Lock()
_tts_breaker_failure_count = 0
_tts_breaker_open_until = 0.0
_RETRYABLE_HTTP_STATUS = {408, 429, 500, 502, 503, 504}


def _get_tts_url() -> str:
    return os.getenv("AI_TTS_URL", "http://tts:8880")


def _get_tts_voice() -> str:
    return os.getenv("AI_TTS_VOICE", "af_sarah")


def _get_tts_timeout() -> float:
    return float(os.getenv("AI_TTS_TIMEOUT_SECONDS", "30"))


def _tts_retry_attempts() -> int:
    try:
        value = int(os.getenv("AI_TTS_RETRY_ATTEMPTS", "3"))
    except ValueError:
        value = 3
    return max(1, min(value, 5))


def _tts_backoff_base_seconds() -> float:
    try:
        value = float(os.getenv("AI_TTS_RETRY_BACKOFF_SECONDS", "0.12"))
    except ValueError:
        value = 0.12
    return max(0.0, min(value, 2.0))


def _tts_backoff_seconds(attempt: int) -> float:
    return _tts_backoff_base_seconds() * (2 ** max(0, attempt - 1))


def _tts_max_total_backoff_seconds() -> float:
    try:
        value = float(os.getenv("AI_TTS_RETRY_MAX_TOTAL_BACKOFF_SECONDS", "0.50"))
    except ValueError:
        value = 0.50
    return max(0.0, min(value, 10.0))


def _tts_sleep(seconds: float) -> None:
    # Avoid blocking worker threads by default during retries.
    if seconds > 0 and os.getenv("AI_TTS_RETRY_SLEEP_ENABLED", "false").lower() == "true":
        time.sleep(seconds)


def _tts_capped_backoff(attempt: int, slept_so_far: float, base_seconds: float, max_total_seconds: float) -> float:
    planned = base_seconds * (2 ** max(0, attempt - 1))
    remaining = max_total_seconds - slept_so_far
    if remaining <= 0.0:
        return 0.0
    return min(planned, remaining)


def _tts_should_retry_status(status_code: int) -> bool:
    return status_code in _RETRYABLE_HTTP_STATUS


def _tts_now() -> float:
    return time.time()


def _tts_breaker_enabled() -> bool:
    return os.getenv("AI_TTS_CIRCUIT_BREAKER_ENABLED", "true").lower() == "true"


def _tts_breaker_threshold() -> int:
    try:
        value = int(os.getenv("AI_TTS_CIRCUIT_BREAKER_FAILURE_THRESHOLD", "5"))
    except ValueError:
        value = 5
    return max(1, min(value, 20))


def _tts_breaker_cooldown_seconds() -> float:
    try:
        value = float(os.getenv("AI_TTS_CIRCUIT_BREAKER_COOLDOWN_SECONDS", "20"))
    except ValueError:
        value = 20.0
    return max(1.0, min(value, 300.0))


def _tts_breaker_is_open(breaker_enabled: bool | None = None) -> bool:
    if breaker_enabled is None:
        breaker_enabled = _tts_breaker_enabled()
    if not breaker_enabled:
        return False
    with _tts_breaker_lock:
        return _tts_now() < _tts_breaker_open_until


def _tts_breaker_reset() -> None:
    global _tts_breaker_failure_count, _tts_breaker_open_until
    with _tts_breaker_lock:
        _tts_breaker_failure_count = 0
        _tts_breaker_open_until = 0.0


def _tts_breaker_metric(event: str) -> None:
    if _inc_ai_circuit_breaker_event is None:
        return
    _inc_ai_circuit_breaker_event("tts", event)


def _tts_breaker_on_success() -> None:
    global _tts_breaker_failure_count, _tts_breaker_open_until
    with _tts_breaker_lock:
        had_state = _tts_breaker_failure_count > 0 or _tts_breaker_open_until > 0.0
        _tts_breaker_failure_count = 0
        _tts_breaker_open_until = 0.0
    if had_state:
        _tts_breaker_metric("close")


def _tts_breaker_on_failure(
    base_url: str,
    *,
    breaker_enabled: bool | None = None,
    threshold: int | None = None,
    cooldown: float | None = None,
) -> None:
    global _tts_breaker_failure_count, _tts_breaker_open_until
    if breaker_enabled is None:
        breaker_enabled = _tts_breaker_enabled()
    if not breaker_enabled:
        return

    if threshold is None:
        threshold = _tts_breaker_threshold()
    if cooldown is None:
        cooldown = _tts_breaker_cooldown_seconds()

    with _tts_breaker_lock:
        _tts_breaker_failure_count += 1
        if _tts_breaker_failure_count < threshold:
            return

        _tts_breaker_open_until = _tts_now() + cooldown
        _tts_breaker_failure_count = 0

    _tts_breaker_metric("open")

    _log.warning("TTS circuit breaker opened base_url=%s cooldown=%.1fs", base_url, cooldown)


def _get_tts_client() -> httpx.Client:
    global _tts_client, _tts_client_timeout
    timeout = _get_tts_timeout()

    with _tts_client_lock:
        if _tts_client is not None and _tts_client_timeout != timeout:
            _tts_client.close()
            _tts_client = None
            _tts_client_timeout = None

        if _tts_client is None:
            _tts_client = httpx.Client(timeout=timeout)
            _tts_client_timeout = timeout

        return _tts_client


def close_tts_client() -> None:
    """Close shared TTS client to avoid leaked sockets in tests/shutdown."""
    global _tts_client, _tts_client_timeout
    with _tts_client_lock:
        if _tts_client is not None:
            _tts_client.close()
            _tts_client = None
            _tts_client_timeout = None
    _tts_breaker_reset()


def tts_enabled() -> bool:
    return os.getenv("AI_TTS_ENABLED", "false").lower() == "true"


def preload_tts_client() -> None:
    """Comprueba que el servicio TTS es accesible al arranque."""
    if not tts_enabled():
        return

    base_url = _get_tts_url()
    retry_attempts = _tts_retry_attempts()
    retry_backoff_base = _tts_backoff_base_seconds()
    retry_max_backoff = _tts_max_total_backoff_seconds()
    breaker_enabled = _tts_breaker_enabled()
    breaker_threshold = _tts_breaker_threshold()
    breaker_cooldown = _tts_breaker_cooldown_seconds()

    if _tts_breaker_is_open(breaker_enabled):
        _tts_breaker_metric("fast_fail")
        _log.warning("TTS circuit breaker open, skipping preload base_url=%s", base_url)
        return

    client = _get_tts_client()
    slept_so_far = 0.0

    for attempt in range(1, retry_attempts + 1):
        try:
            resp = client.get(f"{base_url}/v1/models", timeout=5.0)
            resp.raise_for_status()
            _tts_breaker_on_success()
            return
        except httpx.HTTPStatusError as exc:
            status_code = exc.response.status_code
            if attempt >= retry_attempts or not _tts_should_retry_status(status_code):
                _log.warning(
                    "TTS preload failed base_url=%s status=%s attempt=%s/%s error=%s",
                    base_url,
                    status_code,
                    attempt,
                    retry_attempts,
                    exc,
                )
                _tts_breaker_on_failure(
                    base_url,
                    breaker_enabled=breaker_enabled,
                    threshold=breaker_threshold,
                    cooldown=breaker_cooldown,
                )
                return

            delay = _tts_capped_backoff(attempt, slept_so_far, retry_backoff_base, retry_max_backoff)
            _log.warning(
                "TTS preload transient HTTP error, retrying base_url=%s status=%s attempt=%s/%s backoff=%.3fs",
                base_url,
                status_code,
                attempt,
                retry_attempts,
                delay,
            )
            if _AI_RETRY_COUNTER is not None:
                _AI_RETRY_COUNTER.labels("tts", "retried").inc()
            if delay > 0:
                _tts_sleep(delay)
                slept_so_far += delay
        except httpx.RequestError as exc:
            if attempt >= retry_attempts:
                _log.warning(
                    "TTS preload request error base_url=%s attempt=%s/%s error=%s",
                    base_url,
                    attempt,
                    retry_attempts,
                    exc,
                )
                _tts_breaker_on_failure(
                    base_url,
                    breaker_enabled=breaker_enabled,
                    threshold=breaker_threshold,
                    cooldown=breaker_cooldown,
                )
                return

            delay = _tts_capped_backoff(attempt, slept_so_far, retry_backoff_base, retry_max_backoff)
            _log.warning(
                "TTS preload transient request error, retrying base_url=%s attempt=%s/%s backoff=%.3fs error=%s",
                base_url,
                attempt,
                retry_attempts,
                delay,
                exc,
            )
            if _AI_RETRY_COUNTER is not None:
                _AI_RETRY_COUNTER.labels("tts", "retried").inc()
            if delay > 0:
                _tts_sleep(delay)
                slept_so_far += delay
        except Exception as exc:
            _log.warning("TTS preload unexpected error base_url=%s attempt=%s/%s error=%s", base_url, attempt, retry_attempts, exc, exc_info=True)
            return


def synthesize_speech(text: str, language: str = "es") -> bytes:
    """
    Llama a Kokoro-FastAPI (OpenAI-compatible) y devuelve audio WAV.

    Devuelve b"" si el servicio TTS no está habilitado o falla.
    """
    if not tts_enabled():
        return b""

    if not text or not text.strip():
        return b""

    # Limit to first 1000 chars to avoid very long synthesis times
    text = text[:1000]

    # Map language code to Kokoro voice when language != "es"
    voice = _get_tts_voice()
    if language.startswith("en"):
        voice = "af_sky"

    base_url = _get_tts_url()
    retry_attempts = _tts_retry_attempts()
    retry_backoff_base = _tts_backoff_base_seconds()
    retry_max_backoff = _tts_max_total_backoff_seconds()
    breaker_enabled = _tts_breaker_enabled()
    breaker_threshold = _tts_breaker_threshold()
    breaker_cooldown = _tts_breaker_cooldown_seconds()

    if _tts_breaker_is_open(breaker_enabled):
        _tts_breaker_metric("fast_fail")
        _log.warning("TTS circuit breaker open, fast-fail base_url=%s language=%s", base_url, language)
        return b""

    payload = {
        "model": "kokoro",
        "input": text,
        "voice": voice,
        "response_format": "wav",
        "speed": 1.0,
    }

    try:
        client = _get_tts_client()
        resp: httpx.Response | None = None
        slept_so_far = 0.0

        for attempt in range(1, retry_attempts + 1):
            try:
                resp = client.post(f"{base_url}/v1/audio/speech", json=payload)
                resp.raise_for_status()
                _tts_breaker_on_success()
                break
            except httpx.HTTPStatusError as exc:
                status_code = exc.response.status_code
                if attempt >= retry_attempts or not _tts_should_retry_status(status_code):
                    _log.warning(
                        "TTS HTTP error base_url=%s status=%s voice=%s language=%s attempt=%s/%s error=%s",
                        base_url,
                        status_code,
                        voice,
                        language,
                        attempt,
                        retry_attempts,
                        exc,
                    )
                    if _AI_RETRY_COUNTER is not None:
                        _AI_RETRY_COUNTER.labels("tts", "exhausted").inc()
                    _tts_breaker_on_failure(
                        base_url,
                        breaker_enabled=breaker_enabled,
                        threshold=breaker_threshold,
                        cooldown=breaker_cooldown,
                    )
                    return b""

                delay = _tts_capped_backoff(attempt, slept_so_far, retry_backoff_base, retry_max_backoff)
                _log.warning(
                    "TTS transient HTTP error, retrying base_url=%s status=%s voice=%s language=%s attempt=%s/%s backoff=%.3fs",
                    base_url,
                    status_code,
                    voice,
                    language,
                    attempt,
                    retry_attempts,
                    delay,
                )
                if _AI_RETRY_COUNTER is not None:
                    _AI_RETRY_COUNTER.labels("tts", "retried").inc()
                if delay > 0:
                    _tts_sleep(delay)
                    slept_so_far += delay
            except httpx.RequestError as exc:
                if attempt >= retry_attempts:
                    _log.warning(
                        "TTS request error base_url=%s voice=%s language=%s attempt=%s/%s error=%s",
                        base_url,
                        voice,
                        language,
                        attempt,
                        retry_attempts,
                        exc,
                    )
                    if _AI_RETRY_COUNTER is not None:
                        _AI_RETRY_COUNTER.labels("tts", "exhausted").inc()
                    _tts_breaker_on_failure(
                        base_url,
                        breaker_enabled=breaker_enabled,
                        threshold=breaker_threshold,
                        cooldown=breaker_cooldown,
                    )
                    return b""

                delay = _tts_capped_backoff(attempt, slept_so_far, retry_backoff_base, retry_max_backoff)
                _log.warning(
                    "TTS transient request error, retrying base_url=%s voice=%s language=%s attempt=%s/%s backoff=%.3fs error=%s",
                    base_url,
                    voice,
                    language,
                    attempt,
                    retry_attempts,
                    delay,
                    exc,
                )
                if _AI_RETRY_COUNTER is not None:
                    _AI_RETRY_COUNTER.labels("tts", "retried").inc()
                if delay > 0:
                    _tts_sleep(delay)
                    slept_so_far += delay

        if resp is None:
            return b""

        content = resp.content
        if not content:
            _log.warning("TTS synthesis returned empty payload base_url=%s voice=%s language=%s", base_url, voice, language)
            return b""
        return content
    except Exception as exc:
        _log.warning("TTS synthesis unexpected error base_url=%s voice=%s language=%s error=%s", base_url, voice, language, exc, exc_info=True)
        return b""
