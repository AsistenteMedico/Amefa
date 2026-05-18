import logging
import json
import os
import threading
import time
from typing import Any

import httpx

try:
    from backend.observability.metrics import AI_RETRY_COUNTER as _AI_RETRY_COUNTER
except Exception:  # pragma: no cover
    try:
        from observability.metrics import AI_RETRY_COUNTER as _AI_RETRY_COUNTER
    except Exception:  # pragma: no cover — metrics may be unavailable in unit tests
        _AI_RETRY_COUNTER = None  # type: ignore[assignment]

try:
    from backend.observability.metrics import inc_ai_circuit_breaker_event as _inc_ai_circuit_breaker_event
except Exception:  # pragma: no cover
    try:
        from observability.metrics import inc_ai_circuit_breaker_event as _inc_ai_circuit_breaker_event
    except Exception:  # pragma: no cover
        _inc_ai_circuit_breaker_event = None  # type: ignore[assignment]

try:
    from backend.app.services.circuit_breaker_shared import (
        is_open as _breaker_is_open,
        on_failure as _breaker_on_failure,
        on_success as _breaker_on_success,
        reset as _breaker_reset,
    )
except Exception:  # pragma: no cover
    _breaker_is_open = None
    _breaker_on_failure = None
    _breaker_on_success = None
    _breaker_reset = None

_log = logging.getLogger(__name__)

# Module-level client reused across requests to avoid connection-setup overhead.
# Guarded by a lock so the lazy initialiser is thread-safe.
_llm_client: httpx.Client | None = None
_llm_client_timeout: float | None = None
_llm_client_lock = threading.Lock()
_llm_breaker_lock = threading.Lock()
# Local shadow state keeps compatibility with test-time clock control while shared breaker stays authoritative.
_llm_breaker_failure_count = 0
_llm_breaker_open_until = 0.0
_RETRYABLE_HTTP_STATUS = {408, 429, 500, 502, 503, 504}


def _get_llm_client() -> httpx.Client:
    global _llm_client, _llm_client_timeout
    timeout = float(os.getenv("AI_LLM_TIMEOUT_SECONDS", "20"))

    with _llm_client_lock:
        # Rebuild client if timeout changed at runtime.
        if _llm_client is not None and _llm_client_timeout != timeout:
            _llm_client.close()
            _llm_client = None
            _llm_client_timeout = None

        if _llm_client is None:
            _llm_client = httpx.Client(timeout=timeout)
            _llm_client_timeout = timeout

        return _llm_client


def close_llm_client() -> None:
    """Close the shared LLM client, used on app shutdown and in tests."""
    global _llm_client, _llm_client_timeout
    with _llm_client_lock:
        if _llm_client is not None:
            _llm_client.close()
            _llm_client = None
            _llm_client_timeout = None
    with _llm_breaker_lock:
        global _llm_breaker_failure_count, _llm_breaker_open_until
        _llm_breaker_failure_count = 0
        _llm_breaker_open_until = 0.0
    if _breaker_reset is not None:
        _breaker_reset("llm")


def reset_llm_runtime() -> None:
    """Reset LLM runtime state (client + breaker) for deterministic tests."""
    close_llm_client()


def preload_llm_client() -> None:
    # Keep startup hook lightweight, but create HTTP client so first LLM request is faster.
    _get_llm_client()


def _llm_retry_attempts() -> int:
    try:
        value = int(os.getenv("AI_LLM_RETRY_ATTEMPTS", "3"))
    except ValueError:
        value = 3
    return max(1, min(value, 5))


def _llm_backoff_base_seconds() -> float:
    try:
        value = float(os.getenv("AI_LLM_RETRY_BACKOFF_SECONDS", "0.15"))
    except ValueError:
        value = 0.15
    return max(0.0, min(value, 2.0))


def _llm_backoff_seconds(attempt: int) -> float:
    # Exponential backoff: base, 2*base, 4*base, ...
    return _llm_backoff_base_seconds() * (2 ** max(0, attempt - 1))


def _llm_max_total_backoff_seconds() -> float:
    try:
        value = float(os.getenv("AI_LLM_RETRY_MAX_TOTAL_BACKOFF_SECONDS", "0.60"))
    except ValueError:
        value = 0.60
    return max(0.0, min(value, 10.0))


def _llm_sleep(seconds: float) -> None:
    # Avoid blocking worker threads by default during retries.
    if seconds > 0 and os.getenv("AI_LLM_RETRY_SLEEP_ENABLED", "false").lower() == "true":
        time.sleep(seconds)


def _llm_now() -> float:
    return time.time()


def _llm_capped_backoff(attempt: int, slept_so_far: float, base_seconds: float, max_total_seconds: float) -> float:
    planned = base_seconds * (2 ** max(0, attempt - 1))
    remaining = max_total_seconds - slept_so_far
    if remaining <= 0.0:
        return 0.0
    return min(planned, remaining)


def _llm_should_retry_status(status_code: int) -> bool:
    return status_code in _RETRYABLE_HTTP_STATUS


def _llm_breaker_enabled() -> bool:
    return os.getenv("AI_LLM_CIRCUIT_BREAKER_ENABLED", "true").lower() == "true"


def _llm_breaker_threshold() -> int:
    try:
        value = int(os.getenv("AI_LLM_CIRCUIT_BREAKER_FAILURE_THRESHOLD", "5"))
    except ValueError:
        value = 5
    return max(1, min(value, 20))


def _llm_breaker_cooldown_seconds() -> float:
    try:
        value = float(os.getenv("AI_LLM_CIRCUIT_BREAKER_COOLDOWN_SECONDS", "20"))
    except ValueError:
        value = 20.0
    return max(1.0, min(value, 300.0))


def _llm_breaker_is_open(breaker_enabled: bool | None = None) -> bool:
    global _llm_breaker_failure_count, _llm_breaker_open_until
    if breaker_enabled is None:
        breaker_enabled = _llm_breaker_enabled()
    if not breaker_enabled:
        return False
    if _breaker_is_open is None:
        with _llm_breaker_lock:
            return _llm_now() < _llm_breaker_open_until

    shared_open = _breaker_is_open("llm")
    if not shared_open:
        return False

    with _llm_breaker_lock:
        # If local shadow says cooldown elapsed, force a shared reset to keep behavior deterministic in tests.
        if _llm_breaker_open_until > 0.0 and _llm_now() >= _llm_breaker_open_until:
            if _breaker_reset is not None:
                _breaker_reset("llm")
            _llm_breaker_open_until = 0.0
            _llm_breaker_failure_count = 0
            return False
    return True


def _llm_breaker_metric(event: str) -> None:
    if _inc_ai_circuit_breaker_event is None:
        return
    _inc_ai_circuit_breaker_event("llm", event)


def _llm_breaker_on_success(breaker_enabled: bool | None = None) -> None:
    if breaker_enabled is None:
        breaker_enabled = _llm_breaker_enabled()
    if not breaker_enabled or _breaker_on_success is None:
        return
    had_state = False
    with _llm_breaker_lock:
        global _llm_breaker_failure_count, _llm_breaker_open_until
        had_state = _llm_breaker_failure_count > 0 or _llm_breaker_open_until > 0.0
        _llm_breaker_failure_count = 0
        _llm_breaker_open_until = 0.0

    _breaker_on_success("llm")
    if had_state:
        _llm_breaker_metric("close")


def _llm_breaker_on_failure(
    base_url: str,
    model: str,
    query_type: str,
    *,
    breaker_enabled: bool | None = None,
    threshold: int | None = None,
    cooldown: float | None = None,
) -> None:
    if breaker_enabled is None:
        breaker_enabled = _llm_breaker_enabled()
    if not breaker_enabled or _breaker_on_failure is None:
        return

    if threshold is None:
        threshold = _llm_breaker_threshold()
    if cooldown is None:
        cooldown = _llm_breaker_cooldown_seconds()

    with _llm_breaker_lock:
        global _llm_breaker_failure_count, _llm_breaker_open_until
        _llm_breaker_failure_count += 1

    should_open = _breaker_on_failure(
        "llm",
        threshold=threshold,
        cooldown_seconds=int(cooldown),
    )

    if should_open:
        with _llm_breaker_lock:
            _llm_breaker_open_until = _llm_now() + float(cooldown)
            _llm_breaker_failure_count = 0
        _llm_breaker_metric("open")
        _log.warning(
            "LLM circuit breaker opened (shared across workers) base_url=%s model=%s query_type=%s cooldown=%.1fs",
            base_url,
            model,
            query_type,
            cooldown,
        )
    else:
        _llm_breaker_metric("failure_counted")


def generate_structured_clinical_response(
    *,
    query_type: str,
    transcript: str,
    ocr_text: str,
    urgency_level: str,
    recommended_action: str,
    context_summary: str,
    citations: list[str],
) -> dict[str, Any]:
    if os.getenv("AI_LLM_ENABLED", "false").lower() == "true":
        llm_out = _generate_with_ollama(
            query_type=query_type,
            transcript=transcript,
            ocr_text=ocr_text,
            urgency_level=urgency_level,
            recommended_action=recommended_action,
            context_summary=context_summary,
            citations=citations,
        )
        if llm_out:
            return llm_out

    return _fallback_structured_output(
        query_type=query_type,
        transcript=transcript,
        ocr_text=ocr_text,
        urgency_level=urgency_level,
        recommended_action=recommended_action,
        context_summary=context_summary,
        citations=citations,
    )


def _generate_with_ollama(
    *,
    query_type: str,
    transcript: str,
    ocr_text: str,
    urgency_level: str,
    recommended_action: str,
    context_summary: str,
    citations: list[str],
) -> dict[str, Any] | None:
    base_url = os.getenv("AI_LLM_OLLAMA_URL", "http://ollama:11434")
    model = os.getenv("AI_LLM_MODEL", "llama3.1:8b-instruct")
    retry_attempts = _llm_retry_attempts()
    retry_backoff_base = _llm_backoff_base_seconds()
    retry_max_backoff = _llm_max_total_backoff_seconds()
    breaker_enabled = _llm_breaker_enabled()
    breaker_threshold = _llm_breaker_threshold()
    breaker_cooldown = _llm_breaker_cooldown_seconds()

    if _llm_breaker_is_open(breaker_enabled):
        _llm_breaker_metric("fast_fail")
        _log.warning(
            "LLM circuit breaker open, fast-fail base_url=%s model=%s query_type=%s",
            base_url,
            model,
            query_type,
        )
        return None

    system_prompt = (
        "Eres un asistente clinico orientativo. "
        "No diagnosticas de forma definitiva ni prescribes tratamiento personalizado. "
        "Debes responder SOLO en JSON valido con este esquema exacto: "
        "{"
        "\"patient_friendly_answer\": string,"
        "\"clinical_summary\": string,"
        "\"red_flags\": [string],"
        "\"next_steps\": [string],"
        "\"confidence\": string"
        "}."
    )

    user_payload = {
        "query_type": query_type,
        "transcript": transcript,
        "ocr_text": ocr_text,
        "urgency_level": urgency_level,
        "recommended_action": recommended_action,
        "context_summary": context_summary,
        "citations": citations,
    }

    body = {
        "model": model,
        "prompt": f"SYSTEM:\n{system_prompt}\n\nUSER:\n{json.dumps(user_payload, ensure_ascii=False)}",
        "stream": False,
        "format": "json",
        "options": {
            "temperature": 0.2,
        },
    }

    try:
        client = _get_llm_client()
        resp: httpx.Response | None = None
        slept_so_far = 0.0

        for attempt in range(1, retry_attempts + 1):
            try:
                resp = client.post(f"{base_url}/api/generate", json=body)
                resp.raise_for_status()
                _llm_breaker_on_success(breaker_enabled)
                break
            except httpx.HTTPStatusError as exc:
                status_code = exc.response.status_code
                if attempt >= retry_attempts or not _llm_should_retry_status(status_code):
                    _log.warning(
                        "LLM HTTP error base_url=%s model=%s query_type=%s status=%s attempt=%s/%s error=%s",
                        base_url,
                        model,
                        query_type,
                        status_code,
                        attempt,
                        retry_attempts,
                        exc,
                    )
                    if _AI_RETRY_COUNTER is not None:
                        _AI_RETRY_COUNTER.labels("llm", "exhausted").inc()
                    _llm_breaker_on_failure(
                        base_url,
                        model,
                        query_type,
                        breaker_enabled=breaker_enabled,
                        threshold=breaker_threshold,
                        cooldown=breaker_cooldown,
                    )
                    return None

                delay = _llm_capped_backoff(attempt, slept_so_far, retry_backoff_base, retry_max_backoff)
                _log.warning(
                    "LLM transient HTTP error, retrying base_url=%s model=%s query_type=%s status=%s attempt=%s/%s backoff=%.3fs",
                    base_url,
                    model,
                    query_type,
                    status_code,
                    attempt,
                    retry_attempts,
                    delay,
                )
                if _AI_RETRY_COUNTER is not None:
                    _AI_RETRY_COUNTER.labels("llm", "retried").inc()
                if delay > 0:
                    _llm_sleep(delay)
                    slept_so_far += delay
            except httpx.RequestError as exc:
                if attempt >= retry_attempts:
                    _log.warning(
                        "LLM request error base_url=%s model=%s query_type=%s attempt=%s/%s error=%s",
                        base_url,
                        model,
                        query_type,
                        attempt,
                        retry_attempts,
                        exc,
                    )
                    if _AI_RETRY_COUNTER is not None:
                        _AI_RETRY_COUNTER.labels("llm", "exhausted").inc()
                    _llm_breaker_on_failure(
                        base_url,
                        model,
                        query_type,
                        breaker_enabled=breaker_enabled,
                        threshold=breaker_threshold,
                        cooldown=breaker_cooldown,
                    )
                    return None

                delay = _llm_capped_backoff(attempt, slept_so_far, retry_backoff_base, retry_max_backoff)
                _log.warning(
                    "LLM transient request error, retrying base_url=%s model=%s query_type=%s attempt=%s/%s backoff=%.3fs error=%s",
                    base_url,
                    model,
                    query_type,
                    attempt,
                    retry_attempts,
                    delay,
                    exc,
                )
                if _AI_RETRY_COUNTER is not None:
                    _AI_RETRY_COUNTER.labels("llm", "retried").inc()
                if delay > 0:
                    _llm_sleep(delay)
                    slept_so_far += delay

        if resp is None:
            return None

        raw = resp.json().get("response", "")

        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            _log.warning("LLM invalid response type base_url=%s model=%s query_type=%s", base_url, model, query_type)
            return None

        answer = str(parsed.get("patient_friendly_answer", "")).strip()
        summary = str(parsed.get("clinical_summary", "")).strip()
        red_flags = parsed.get("red_flags", [])
        next_steps = parsed.get("next_steps", [])
        conf = str(parsed.get("confidence", "0.70")).strip() or "0.70"

        if not answer:
            _log.warning("LLM empty patient_friendly_answer base_url=%s model=%s query_type=%s", base_url, model, query_type)
            return None

        return {
            "patient_friendly_answer": answer,
            "clinical_summary": summary or "Analisis orientativo generado por LLM clinico.",
            "red_flags": [str(item) for item in red_flags] if isinstance(red_flags, list) else [],
            "next_steps": [str(item) for item in next_steps] if isinstance(next_steps, list) else [],
            "confidence": conf,
        }
    except json.JSONDecodeError as exc:
        _log.warning("LLM JSON decode error base_url=%s model=%s query_type=%s error=%s", base_url, model, query_type, exc)
        return None
    except Exception as exc:
        _log.warning(
            "LLM unexpected error base_url=%s model=%s query_type=%s error=%s",
            base_url,
            model,
            query_type,
            exc,
            exc_info=True,
        )
        return None


def _fallback_structured_output(
    *,
    query_type: str,
    transcript: str,
    ocr_text: str,
    urgency_level: str,
    recommended_action: str,
    context_summary: str,
    citations: list[str],
) -> dict[str, Any]:
    red_flags: list[str] = []
    normalized = (transcript + " " + ocr_text).lower()
    if "dolor de pecho" in normalized:
        red_flags.append("Dolor toracico reportado")
    if "no puedo respirar" in normalized or "dificultad respiratoria" in normalized:
        red_flags.append("Compromiso respiratorio")

    next_steps = [recommended_action]
    if citations:
        next_steps.append("Verificar informacion en fuentes clinicas citadas.")

    patient_answer = (
        f"Orientacion ({query_type}): {context_summary} "
        f"Nivel de urgencia: {urgency_level}. {recommended_action}"
    )

    return {
        "patient_friendly_answer": patient_answer,
        "clinical_summary": context_summary,
        "red_flags": red_flags,
        "next_steps": next_steps,
        "confidence": "0.70",
    }
