import json
import logging
import os
import threading
import time
import hashlib
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import replace
from typing import Any, Protocol
from collections.abc import Callable

import httpx
from backend.app.config import LLMConfig, _parse_llm_base_url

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
_RETRYABLE_HTTP_STATUS = {408, 429, 500, 502, 503, 504}

# ── LLM response cache (opt-in) ───────────────────────────────────────────────
# Desactivado por defecto: LLM_CACHE_ENABLED=false
# Activar solo en entornos donde sea aceptable reusar respuestas idénticas.
# TTL recomendado ≤ 5 min para no servir contexto clínico obsoleto.

_llm_cache_client: object | None = None
_llm_cache_lock = threading.Lock()


def _get_llm_cache_client() -> object | None:
    global _llm_cache_client
    if os.getenv("LLM_CACHE_ENABLED", "false").lower() != "true":
        return None
    with _llm_cache_lock:
        if _llm_cache_client is not None:
            return _llm_cache_client
        try:
            import redis as _redis  # type: ignore[import-untyped]
            url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
            client = _redis.from_url(url, decode_responses=True, socket_timeout=1)
            client.ping()
            _llm_cache_client = client
            _log.info("LLM cache: Redis conectado a %s", url)
        except Exception as exc:
            _log.warning("LLM cache: Redis no disponible, caché desactivada: %s", exc)
    return _llm_cache_client


def _llm_cache_key(
    provider: str,
    model: str,
    query_type: str,
    transcript: str,
    ocr_text: str,
    cache_scope: str,
    api_key_fingerprint: str,
) -> str:
    content = f"{cache_scope}|{api_key_fingerprint}|{provider}|{model}|{query_type}|{transcript}|{ocr_text}"
    return "ameba:llm_cache:" + json.dumps(content, sort_keys=True).__hash__().__abs__().__format__("016x")[:16]


def _llm_cache_get(key: str) -> dict[str, Any] | None:
    try:
        from backend.observability.metrics import LLM_CACHE_OPS
    except Exception:
        LLM_CACHE_OPS = None  # type: ignore[assignment]
    client = _get_llm_cache_client()
    if client is None:
        return None
    try:
        import hashlib, json as _json  # noqa: E401
        data = client.get(key)  # type: ignore[union-attr]
        if data:
            if LLM_CACHE_OPS:
                LLM_CACHE_OPS.labels(result="hit").inc()
            return _json.loads(data)
        if LLM_CACHE_OPS:
            LLM_CACHE_OPS.labels(result="miss").inc()
    except Exception as exc:
        _log.debug("LLM cache get error: %s", exc)
        if LLM_CACHE_OPS:
            LLM_CACHE_OPS.labels(result="error").inc()
    return None


def _llm_cache_set(key: str, value: dict[str, Any]) -> None:
    try:
        from backend.observability.metrics import LLM_CACHE_OPS
    except Exception:
        LLM_CACHE_OPS = None  # type: ignore[assignment]
    client = _get_llm_cache_client()
    if client is None:
        return
    try:
        import json as _json
        ttl = int(os.getenv("LLM_CACHE_TTL_SECONDS", "300"))
        client.setex(key, ttl, _json.dumps(value))  # type: ignore[union-attr]
        if LLM_CACHE_OPS:
            LLM_CACHE_OPS.labels(result="set").inc()
    except Exception as exc:
        _log.debug("LLM cache set error: %s", exc)
        if LLM_CACHE_OPS:
            LLM_CACHE_OPS.labels(result="error").inc()


class LlmRuntimeProtocol(Protocol):
    def generate_structured_clinical_response(
        self,
        *,
        query_type: str,
        transcript: str,
        ocr_text: str,
        urgency_level: str,
        recommended_action: str,
        context_summary: str,
        citations: list[str],
    ) -> dict[str, Any]:
        ...


_llm_settings_provider_lock = threading.Lock()
_llm_settings_provider: Callable[[], LLMConfig] = LLMConfig.from_env
_llm_api_key_override: ContextVar[str | None] = ContextVar("llm_api_key_override", default=None)
_llm_cache_scope_override: ContextVar[str | None] = ContextVar("llm_cache_scope_override", default=None)


def _api_key_fingerprint(api_key: str | None) -> str:
    normalized = (api_key or "").strip()
    if not normalized:
        return "no-key"
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:12]


def _current_llm_cache_scope() -> str:
    return (_llm_cache_scope_override.get() or "global").strip().lower() or "global"


def get_llm_settings() -> LLMConfig:
    with _llm_settings_provider_lock:
        provider = _llm_settings_provider
    cfg = provider()
    override_api_key = _llm_api_key_override.get()
    if override_api_key is None:
        return cfg
    return replace(cfg, api_key=override_api_key)


@contextmanager
def llm_settings_override(*, api_key: str | None, cache_scope: str | None = None):
    api_key_token = _llm_api_key_override.set((api_key or "").strip() or None)
    cache_scope_token = _llm_cache_scope_override.set((cache_scope or "").strip().lower() or None)
    try:
        yield
    finally:
        _llm_cache_scope_override.reset(cache_scope_token)
        _llm_api_key_override.reset(api_key_token)


def set_llm_settings_provider(provider: Callable[[], LLMConfig]) -> None:
    global _llm_settings_provider
    with _llm_settings_provider_lock:
        _llm_settings_provider = provider


def reset_llm_settings_provider() -> None:
    global _llm_settings_provider
    with _llm_settings_provider_lock:
        _llm_settings_provider = LLMConfig.from_env


class LlmRuntime:
    """Encapsulates mutable LLM runtime state (client + breaker shadow state)."""

    def __init__(self) -> None:
        self._llm_client: httpx.Client | None = None
        self._llm_client_timeout: float | None = None
        self._llm_client_lock = threading.Lock()
        self._llm_breaker_lock = threading.Lock()
        self._llm_breaker_failure_count = 0
        self._llm_breaker_open_until = 0.0

    def export_state(self) -> dict[str, object]:
        with self._llm_client_lock, self._llm_breaker_lock:
            return {
                "client": self._llm_client,
                "client_timeout": self._llm_client_timeout,
                "breaker_failure_count": self._llm_breaker_failure_count,
                "breaker_open_until": self._llm_breaker_open_until,
            }

    def import_breaker_state(self, failure_count: int, open_until: float) -> None:
        with self._llm_breaker_lock:
            self._llm_breaker_failure_count = int(failure_count)
            self._llm_breaker_open_until = float(open_until)

    def _get_llm_client(self) -> httpx.Client:
        timeout = float(get_llm_settings().timeout_seconds)

        with self._llm_client_lock:
            if self._llm_client is not None and self._llm_client_timeout != timeout:
                self._llm_client.close()
                self._llm_client = None
                self._llm_client_timeout = None

            if self._llm_client is None:
                self._llm_client = httpx.Client(timeout=timeout)
                self._llm_client_timeout = timeout

            return self._llm_client

    def close(self) -> None:
        with self._llm_client_lock:
            if self._llm_client is not None:
                self._llm_client.close()
                self._llm_client = None
                self._llm_client_timeout = None
        with self._llm_breaker_lock:
            self._llm_breaker_failure_count = 0
            self._llm_breaker_open_until = 0.0
        if _breaker_reset is not None:
            _breaker_reset("llm")

    def preload(self) -> None:
        self._get_llm_client()

    def _retry_attempts(self) -> int:
        return int(get_llm_settings().retry_attempts)

    def _backoff_base_seconds(self) -> float:
        return float(get_llm_settings().retry_backoff_seconds)

    def _max_total_backoff_seconds(self) -> float:
        return float(get_llm_settings().retry_max_total_backoff_seconds)

    def _sleep(self, seconds: float) -> None:
        if seconds > 0 and get_llm_settings().retry_sleep_enabled:
            time.sleep(seconds)

    def _now(self) -> float:
        return time.time()

    def _capped_backoff(self, attempt: int, slept_so_far: float, base_seconds: float, max_total_seconds: float) -> float:
        planned = base_seconds * (2 ** max(0, attempt - 1))
        remaining = max_total_seconds - slept_so_far
        if remaining <= 0.0:
            return 0.0
        return min(planned, remaining)

    def _should_retry_status(self, status_code: int) -> bool:
        return status_code in _RETRYABLE_HTTP_STATUS

    def _breaker_enabled(self) -> bool:
        return bool(get_llm_settings().circuit_breaker_enabled)

    def _breaker_threshold(self) -> int:
        return int(get_llm_settings().circuit_breaker_failure_threshold)

    def _breaker_cooldown_seconds(self) -> float:
        return float(get_llm_settings().circuit_breaker_cooldown_seconds)

    def _breaker_is_open(self, breaker_enabled: bool | None = None) -> bool:
        if breaker_enabled is None:
            breaker_enabled = self._breaker_enabled()
        if not breaker_enabled:
            return False
        if _breaker_is_open is None:
            with self._llm_breaker_lock:
                return self._now() < self._llm_breaker_open_until

        shared_open = _breaker_is_open("llm")
        if not shared_open:
            return False

        with self._llm_breaker_lock:
            if self._llm_breaker_open_until > 0.0 and self._now() >= self._llm_breaker_open_until:
                if _breaker_reset is not None:
                    _breaker_reset("llm")
                self._llm_breaker_open_until = 0.0
                self._llm_breaker_failure_count = 0
                return False
        return True

    def _breaker_metric(self, event: str) -> None:
        if _inc_ai_circuit_breaker_event is None:
            return
        _inc_ai_circuit_breaker_event("llm", event)

    def _breaker_on_success(self, breaker_enabled: bool | None = None) -> None:
        if breaker_enabled is None:
            breaker_enabled = self._breaker_enabled()
        if not breaker_enabled or _breaker_on_success is None:
            return
        had_state = False
        with self._llm_breaker_lock:
            had_state = self._llm_breaker_failure_count > 0 or self._llm_breaker_open_until > 0.0
            self._llm_breaker_failure_count = 0
            self._llm_breaker_open_until = 0.0

        _breaker_on_success("llm")
        if had_state:
            self._breaker_metric("close")

    def _breaker_on_failure(
        self,
        base_url: str,
        model: str,
        query_type: str,
        *,
        breaker_enabled: bool | None = None,
        threshold: int | None = None,
        cooldown: float | None = None,
    ) -> None:
        if breaker_enabled is None:
            breaker_enabled = self._breaker_enabled()
        if not breaker_enabled or _breaker_on_failure is None:
            return

        if threshold is None:
            threshold = self._breaker_threshold()
        if cooldown is None:
            cooldown = self._breaker_cooldown_seconds()

        with self._llm_breaker_lock:
            self._llm_breaker_failure_count += 1

        should_open = _breaker_on_failure(
            "llm",
            threshold=threshold,
            cooldown_seconds=int(cooldown),
        )

        if should_open:
            with self._llm_breaker_lock:
                self._llm_breaker_open_until = self._now() + float(cooldown)
                self._llm_breaker_failure_count = 0
            self._breaker_metric("open")
            _log.warning(
                "LLM circuit breaker opened (shared across workers) base_url=%s model=%s query_type=%s cooldown=%.1fs",
                base_url,
                model,
                query_type,
                cooldown,
            )
        else:
            self._breaker_metric("failure_counted")

    def _provider_headers(self, cfg: LLMConfig) -> dict[str, str]:
        headers: dict[str, str] = {}
        if cfg.provider == "gemini":
            if cfg.api_key:
                headers["x-goog-api-key"] = cfg.api_key
            return headers
        if cfg.api_key:
            headers["Authorization"] = f"Bearer {cfg.api_key}"
        return headers

    def _post_json(
        self,
        client: httpx.Client,
        url: str,
        body: dict[str, Any],
        headers: dict[str, str],
    ) -> httpx.Response:
        if headers:
            return client.post(url, json=body, headers=headers)
        return client.post(url, json=body)

    def _provider_system_prompt(self) -> str:
        return (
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

    def _request_ollama(
        self,
        client: httpx.Client,
        *,
        cfg: LLMConfig,
        base_url: str,
        system_prompt: str,
        user_payload: dict[str, Any],
    ) -> httpx.Response:
        body = {
            "model": cfg.model,
            "prompt": f"SYSTEM:\n{system_prompt}\n\nUSER:\n{json.dumps(user_payload, ensure_ascii=False)}",
            "stream": False,
            "format": "json",
            "options": {
                "temperature": 0.2,
            },
        }
        return self._post_json(client, f"{base_url}/api/generate", body, self._provider_headers(cfg))

    def _request_openai_compatible(
        self,
        client: httpx.Client,
        *,
        cfg: LLMConfig,
        base_url: str,
        system_prompt: str,
        user_payload: dict[str, Any],
    ) -> httpx.Response:
        body = {
            "model": cfg.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.2,
        }
        return self._post_json(client, f"{base_url}/chat/completions", body, self._provider_headers(cfg))

    def _request_gemini(
        self,
        client: httpx.Client,
        *,
        cfg: LLMConfig,
        base_url: str,
        system_prompt: str,
        user_payload: dict[str, Any],
    ) -> httpx.Response:
        if not cfg.api_key:
            raise ValueError("AI_LLM_API_KEY is required when AI_LLM_PROVIDER=gemini")

        try:
            max_output_tokens = int(os.getenv("AI_LLM_GEMINI_MAX_OUTPUT_TOKENS", "1024"))
        except (TypeError, ValueError):
            max_output_tokens = 1024
        max_output_tokens = max(64, min(8192, max_output_tokens))

        body = {
            "system_instruction": {
                "parts": [{"text": system_prompt}],
            },
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": json.dumps(user_payload, ensure_ascii=False)}],
                }
            ],
            "generationConfig": {
                "temperature": 0.2,
                "responseMimeType": "application/json",
                "maxOutputTokens": max_output_tokens,
            },
        }
        return self._post_json(
            client,
            f"{base_url}/models/{cfg.model}:generateContent",
            body,
            self._provider_headers(cfg),
        )

    def _request_provider(
        self,
        client: httpx.Client,
        *,
        cfg: LLMConfig,
        base_url: str,
        system_prompt: str,
        user_payload: dict[str, Any],
    ) -> httpx.Response:
        if cfg.provider == "ollama":
            return self._request_ollama(
                client,
                cfg=cfg,
                base_url=base_url,
                system_prompt=system_prompt,
                user_payload=user_payload,
            )
        if cfg.provider == "openai_compatible":
            return self._request_openai_compatible(
                client,
                cfg=cfg,
                base_url=base_url,
                system_prompt=system_prompt,
                user_payload=user_payload,
            )
        if cfg.provider == "gemini":
            return self._request_gemini(
                client,
                cfg=cfg,
                base_url=base_url,
                system_prompt=system_prompt,
                user_payload=user_payload,
            )
        raise ValueError(f"Unsupported AI_LLM_PROVIDER: {cfg.provider}")

    def _extract_provider_raw_text(self, cfg: LLMConfig, response: httpx.Response) -> str:
        payload = response.json()
        if cfg.provider == "ollama":
            return str(payload.get("response", ""))

        if cfg.provider == "gemini":
            candidates = payload.get("candidates")
            if not isinstance(candidates, list) or not candidates:
                raise ValueError("LLM response missing candidates")

            first = candidates[0] if isinstance(candidates[0], dict) else {}
            content = first.get("content", {}) if isinstance(first, dict) else {}
            parts = content.get("parts", []) if isinstance(content, dict) else []
            if not isinstance(parts, list) or not parts:
                raise ValueError("LLM response missing candidate text")

            text_parts: list[str] = []
            for part in parts:
                if isinstance(part, dict):
                    text = part.get("text")
                    if text is not None:
                        text_parts.append(str(text))
                else:
                    text_parts.append(str(part))

            raw = "".join(text_parts).strip()
            if not raw:
                raise ValueError("LLM response missing candidate text")
            return raw

        choices = payload.get("choices")
        if not isinstance(choices, list) or not choices:
            raise ValueError("LLM response missing choices")
        message = choices[0].get("message", {}) if isinstance(choices[0], dict) else {}
        raw = message.get("content", "")
        if isinstance(raw, list):
            parts: list[str] = []
            for item in raw:
                if isinstance(item, dict):
                    parts.append(str(item.get("text", item.get("content", ""))))
                else:
                    parts.append(str(item))
            return "".join(parts)
        return str(raw)

    def _normalize_structured_output(
        self,
        raw: str,
        *,
        provider: str,
        base_url: str,
        model: str,
        query_type: str,
    ) -> dict[str, Any] | None:
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            _log.warning(
                "LLM invalid response type provider=%s base_url=%s model=%s query_type=%s",
                provider,
                base_url,
                model,
                query_type,
            )
            return None

        answer = str(parsed.get("patient_friendly_answer", "")).strip()
        summary = str(parsed.get("clinical_summary", "")).strip()
        red_flags = parsed.get("red_flags", [])
        next_steps = parsed.get("next_steps", [])
        conf = str(parsed.get("confidence", "0.70")).strip() or "0.70"

        if not answer:
            _log.warning(
                "LLM empty patient_friendly_answer provider=%s base_url=%s model=%s query_type=%s",
                provider,
                base_url,
                model,
                query_type,
            )
            return None

        return {
            "patient_friendly_answer": answer,
            "clinical_summary": summary or "Analisis orientativo generado por LLM clinico.",
            "red_flags": [str(item) for item in red_flags] if isinstance(red_flags, list) else [],
            "next_steps": [str(item) for item in next_steps] if isinstance(next_steps, list) else [],
            "confidence": conf,
        }

    def generate_structured_clinical_response(
        self,
        *,
        query_type: str,
        transcript: str,
        ocr_text: str,
        urgency_level: str,
        recommended_action: str,
        context_summary: str,
        citations: list[str],
    ) -> dict[str, Any]:
        cfg = get_llm_settings()

        # Caché de respuestas LLM (opt-in, desactivada por defecto)
        _cache_key = _llm_cache_key(
            cfg.provider,
            cfg.model,
            query_type,
            transcript,
            ocr_text,
            _current_llm_cache_scope(),
            _api_key_fingerprint(cfg.api_key),
        )
        cached = _llm_cache_get(_cache_key)
        if cached is not None:
            return cached

        if cfg.enabled:
            llm_out = self._generate_with_provider(
                query_type=query_type,
                transcript=transcript,
                ocr_text=ocr_text,
                urgency_level=urgency_level,
                recommended_action=recommended_action,
                context_summary=context_summary,
                citations=citations,
            )
            if llm_out:
                _llm_cache_set(_cache_key, llm_out)
                return llm_out

        result = self._fallback_structured_output(
            query_type=query_type,
            transcript=transcript,
            ocr_text=ocr_text,
            urgency_level=urgency_level,
            recommended_action=recommended_action,
            context_summary=context_summary,
            citations=citations,
        )
        return result

    def _generate_with_provider(
        self,
        *,
        query_type: str,
        transcript: str,
        ocr_text: str,
        urgency_level: str,
        recommended_action: str,
        context_summary: str,
        citations: list[str],
    ) -> dict[str, Any] | None:
        cfg = get_llm_settings()
        try:
            base_url = _parse_llm_base_url(cfg.provider, cfg.base_url)
        except ValueError as exc:
            _log.error("LLM invalid config provider=%s base_url=%s: %s", cfg.provider, cfg.base_url, exc)
            return None
        provider = cfg.provider
        model = cfg.model
        retry_attempts = int(cfg.retry_attempts)
        retry_backoff_base = float(cfg.retry_backoff_seconds)
        retry_max_backoff = float(cfg.retry_max_total_backoff_seconds)
        breaker_enabled = bool(cfg.circuit_breaker_enabled)
        breaker_threshold = int(cfg.circuit_breaker_failure_threshold)
        breaker_cooldown = float(cfg.circuit_breaker_cooldown_seconds)

        if self._breaker_is_open(breaker_enabled):
            self._breaker_metric("fast_fail")
            _log.warning(
                "LLM circuit breaker open, fast-fail provider=%s base_url=%s model=%s query_type=%s",
                provider,
                base_url,
                model,
                query_type,
            )
            return None

        system_prompt = self._provider_system_prompt()

        user_payload = {
            "query_type": query_type,
            "transcript": transcript,
            "ocr_text": ocr_text,
            "urgency_level": urgency_level,
            "recommended_action": recommended_action,
            "context_summary": context_summary,
            "citations": citations,
        }

        try:
            client = self._get_llm_client()
            resp: httpx.Response | None = None
            slept_so_far = 0.0

            for attempt in range(1, retry_attempts + 1):
                try:
                    resp = self._request_provider(
                        client,
                        cfg=cfg,
                        base_url=base_url,
                        system_prompt=system_prompt,
                        user_payload=user_payload,
                    )
                    resp.raise_for_status()
                    self._breaker_on_success(breaker_enabled)
                    break
                except httpx.HTTPStatusError as exc:
                    status_code = exc.response.status_code
                    if attempt >= retry_attempts or not self._should_retry_status(status_code):
                        _log.warning(
                            "LLM HTTP error provider=%s base_url=%s model=%s query_type=%s status=%s attempt=%s/%s error=%s",
                            provider,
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
                        self._breaker_on_failure(
                            base_url,
                            model,
                            query_type,
                            breaker_enabled=breaker_enabled,
                            threshold=breaker_threshold,
                            cooldown=breaker_cooldown,
                        )
                        return None

                    delay = self._capped_backoff(attempt, slept_so_far, retry_backoff_base, retry_max_backoff)
                    _log.warning(
                        "LLM transient HTTP error, retrying provider=%s base_url=%s model=%s query_type=%s status=%s attempt=%s/%s backoff=%.3fs",
                        provider,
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
                        self._sleep(delay)
                        slept_so_far += delay
                except httpx.RequestError as exc:
                    if attempt >= retry_attempts:
                        _log.warning(
                            "LLM request error provider=%s base_url=%s model=%s query_type=%s attempt=%s/%s error=%s",
                            provider,
                            base_url,
                            model,
                            query_type,
                            attempt,
                            retry_attempts,
                            exc,
                        )
                        if _AI_RETRY_COUNTER is not None:
                            _AI_RETRY_COUNTER.labels("llm", "exhausted").inc()
                        self._breaker_on_failure(
                            base_url,
                            model,
                            query_type,
                            breaker_enabled=breaker_enabled,
                            threshold=breaker_threshold,
                            cooldown=breaker_cooldown,
                        )
                        return None

                    delay = self._capped_backoff(attempt, slept_so_far, retry_backoff_base, retry_max_backoff)
                    _log.warning(
                        "LLM transient request error, retrying provider=%s base_url=%s model=%s query_type=%s attempt=%s/%s backoff=%.3fs error=%s",
                        provider,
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
                        self._sleep(delay)
                        slept_so_far += delay

            if resp is None:
                return None

            raw = self._extract_provider_raw_text(cfg, resp)
            return self._normalize_structured_output(
                raw,
                provider=provider,
                base_url=base_url,
                model=model,
                query_type=query_type,
            )
        except json.JSONDecodeError as exc:
            _log.warning(
                "LLM JSON decode error provider=%s base_url=%s model=%s query_type=%s error=%s",
                provider,
                base_url,
                model,
                query_type,
                exc,
            )
            return None
        except ValueError as exc:
            _log.warning(
                "LLM invalid provider response provider=%s base_url=%s model=%s query_type=%s error=%s",
                provider,
                base_url,
                model,
                query_type,
                exc,
            )
            return None
        except Exception as exc:
            _log.warning(
                "LLM unexpected error provider=%s base_url=%s model=%s query_type=%s error=%s",
                provider,
                base_url,
                model,
                query_type,
                exc,
                exc_info=True,
            )
            return None

    def _generate_with_ollama(
        self,
        *,
        query_type: str,
        transcript: str,
        ocr_text: str,
        urgency_level: str,
        recommended_action: str,
        context_summary: str,
        citations: list[str],
    ) -> dict[str, Any] | None:
        return self._generate_with_provider(
            query_type=query_type,
            transcript=transcript,
            ocr_text=ocr_text,
            urgency_level=urgency_level,
            recommended_action=recommended_action,
            context_summary=context_summary,
            citations=citations,
        )

    def _fallback_structured_output(
        self,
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


_llm_runtime = LlmRuntime()
# Compatibility mirrors used by legacy tests during migration.
_llm_client: httpx.Client | None = None
_llm_client_timeout: float | None = None
_llm_breaker_failure_count = 0
_llm_breaker_open_until = 0.0


def _sync_compat_from_runtime() -> None:
    global _llm_client, _llm_client_timeout, _llm_breaker_failure_count, _llm_breaker_open_until
    state = _llm_runtime.export_state()
    _llm_client = state["client"]  # type: ignore[assignment]
    _llm_client_timeout = state["client_timeout"]  # type: ignore[assignment]
    _llm_breaker_failure_count = int(state["breaker_failure_count"])
    _llm_breaker_open_until = float(state["breaker_open_until"])


def _sync_runtime_breaker_from_compat() -> None:
    _llm_runtime.import_breaker_state(_llm_breaker_failure_count, _llm_breaker_open_until)


def get_llm_runtime() -> LlmRuntime:
    return _llm_runtime


def set_llm_runtime(runtime: LlmRuntime) -> None:
    global _llm_runtime
    _llm_runtime = runtime
    _sync_compat_from_runtime()


def _get_llm_client() -> httpx.Client:
    client = _llm_runtime._get_llm_client()
    _sync_compat_from_runtime()
    return client


def close_llm_client() -> None:
    _llm_runtime.close()
    _sync_compat_from_runtime()


def reset_llm_runtime() -> None:
    close_llm_client()


def preload_llm_client() -> None:
    _llm_runtime.preload()
    _sync_compat_from_runtime()


def _llm_retry_attempts() -> int:
    return _llm_runtime._retry_attempts()


def _llm_backoff_base_seconds() -> float:
    return _llm_runtime._backoff_base_seconds()


def _llm_backoff_seconds(attempt: int) -> float:
    return _llm_runtime._backoff_base_seconds() * (2 ** max(0, attempt - 1))


def _llm_max_total_backoff_seconds() -> float:
    return _llm_runtime._max_total_backoff_seconds()


def _llm_sleep(seconds: float) -> None:
    _llm_runtime._sleep(seconds)


def _llm_now() -> float:
    return _llm_runtime._now()


def _llm_capped_backoff(attempt: int, slept_so_far: float, base_seconds: float, max_total_seconds: float) -> float:
    return _llm_runtime._capped_backoff(attempt, slept_so_far, base_seconds, max_total_seconds)


def _llm_should_retry_status(status_code: int) -> bool:
    return _llm_runtime._should_retry_status(status_code)


def _llm_breaker_enabled() -> bool:
    return _llm_runtime._breaker_enabled()


def _llm_breaker_threshold() -> int:
    return _llm_runtime._breaker_threshold()


def _llm_breaker_cooldown_seconds() -> float:
    return _llm_runtime._breaker_cooldown_seconds()


def _llm_breaker_is_open(breaker_enabled: bool | None = None) -> bool:
    _sync_runtime_breaker_from_compat()
    result = _llm_runtime._breaker_is_open(breaker_enabled)
    _sync_compat_from_runtime()
    return result


def _llm_breaker_metric(event: str) -> None:
    _llm_runtime._breaker_metric(event)


def _llm_breaker_on_success(breaker_enabled: bool | None = None) -> None:
    _sync_runtime_breaker_from_compat()
    _llm_runtime._breaker_on_success(breaker_enabled)
    _sync_compat_from_runtime()


def _llm_breaker_on_failure(
    base_url: str,
    model: str,
    query_type: str,
    *,
    breaker_enabled: bool | None = None,
    threshold: int | None = None,
    cooldown: float | None = None,
) -> None:
    _sync_runtime_breaker_from_compat()
    _llm_runtime._breaker_on_failure(
        base_url,
        model,
        query_type,
        breaker_enabled=breaker_enabled,
        threshold=threshold,
        cooldown=cooldown,
    )
    _sync_compat_from_runtime()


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
    return _llm_runtime.generate_structured_clinical_response(
        query_type=query_type,
        transcript=transcript,
        ocr_text=ocr_text,
        urgency_level=urgency_level,
        recommended_action=recommended_action,
        context_summary=context_summary,
        citations=citations,
    )


def _generate_with_provider(
    *,
    query_type: str,
    transcript: str,
    ocr_text: str,
    urgency_level: str,
    recommended_action: str,
    context_summary: str,
    citations: list[str],
) -> dict[str, Any] | None:
    return _llm_runtime._generate_with_provider(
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
    return _llm_runtime._generate_with_ollama(
        query_type=query_type,
        transcript=transcript,
        ocr_text=ocr_text,
        urgency_level=urgency_level,
        recommended_action=recommended_action,
        context_summary=context_summary,
        citations=citations,
    )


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
    return _llm_runtime._fallback_structured_output(
        query_type=query_type,
        transcript=transcript,
        ocr_text=ocr_text,
        urgency_level=urgency_level,
        recommended_action=recommended_action,
        context_summary=context_summary,
        citations=citations,
    )
