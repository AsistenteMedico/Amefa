import httpx

from backend.app.services import llm_service


class _FakeLLMResponse:
    def __init__(self, *, status_code: int = 200, payload: dict | None = None) -> None:
        self.status_code = status_code
        self._payload = payload or {}
        self.request = httpx.Request("POST", "http://ollama:11434/api/generate")

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            response = httpx.Response(self.status_code, request=self.request)
            raise httpx.HTTPStatusError("http error", request=self.request, response=response)

    def json(self) -> dict:
        return self._payload


class _TransientThenSuccessLLMClient:
    def __init__(self, failures: int) -> None:
        self.calls = 0
        self.failures = failures

    def post(self, _url: str, json: dict):
        self.calls += 1
        if self.calls <= self.failures:
            return _FakeLLMResponse(status_code=503)

        return _FakeLLMResponse(
            status_code=200,
            payload={
                "response": '{"patient_friendly_answer":"ok","clinical_summary":"sum","red_flags":[],"next_steps":[],"confidence":"0.80"}'
            },
        )


class _AlwaysHTTP400LLMClient:
    def __init__(self) -> None:
        self.calls = 0

    def post(self, _url: str, json: dict):
        self.calls += 1
        return _FakeLLMResponse(status_code=400)


class _AlwaysHTTP503LLMClient:
    def __init__(self) -> None:
        self.calls = 0

    def post(self, _url: str, json: dict):
        self.calls += 1
        return _FakeLLMResponse(status_code=503)


class _UnexpectedLLMClient:
    def __init__(self) -> None:
        self.calls = 0

    def post(self, _url: str, json: dict):
        self.calls += 1
        raise AssertionError("client.post no deberia ejecutarse con una URL Ollama invalida")


class _OpenAICompatibleClient:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict, dict | None]] = []

    def post(self, url: str, json: dict, headers: dict | None = None):
        self.calls.append((url, json, headers))
        return _FakeLLMResponse(
            status_code=200,
            payload={
                "choices": [
                    {
                        "message": {
                            "content": '{"patient_friendly_answer":"ok-openai","clinical_summary":"sum","red_flags":[],"next_steps":[],"confidence":"0.81"}'
                        }
                    }
                ]
            },
        )


class _GeminiNativeClient:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict, dict | None]] = []

    def post(self, url: str, json: dict, headers: dict | None = None):
        self.calls.append((url, json, headers))
        return _FakeLLMResponse(
            status_code=200,
            payload={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": '{"patient_friendly_answer":"ok-gemini","clinical_summary":"sum","red_flags":[],"next_steps":[],"confidence":"0.84"}'
                                }
                            ]
                        }
                    }
                ]
            },
        )


def test_llm_client_reused_when_timeout_unchanged(monkeypatch) -> None:
    monkeypatch.setenv("AI_LLM_TIMEOUT_SECONDS", "20")
    llm_service.close_llm_client()

    first = llm_service._get_llm_client()
    second = llm_service._get_llm_client()

    assert isinstance(first, httpx.Client)
    assert first is second

    llm_service.close_llm_client()


def test_llm_client_recreated_when_timeout_changes(monkeypatch) -> None:
    monkeypatch.setenv("AI_LLM_TIMEOUT_SECONDS", "20")
    llm_service.close_llm_client()

    first = llm_service._get_llm_client()
    assert not first.is_closed

    monkeypatch.setenv("AI_LLM_TIMEOUT_SECONDS", "35")
    second = llm_service._get_llm_client()

    assert second is not first
    assert first.is_closed
    assert not second.is_closed

    llm_service.close_llm_client()


def test_close_llm_client_is_idempotent(monkeypatch) -> None:
    monkeypatch.setenv("AI_LLM_TIMEOUT_SECONDS", "20")
    llm_service.close_llm_client()
    llm_service._get_llm_client()

    llm_service.close_llm_client()
    llm_service.close_llm_client()

    assert llm_service._llm_client is None
    assert llm_service._llm_client_timeout is None


def test_llm_retries_transient_http_and_then_succeeds(monkeypatch) -> None:
    runtime = llm_service.get_llm_runtime()
    client = _TransientThenSuccessLLMClient(failures=2)
    monkeypatch.setenv("AI_LLM_RETRY_ATTEMPTS", "3")
    monkeypatch.setattr(runtime, "_get_llm_client", lambda: client)
    monkeypatch.setattr(runtime, "_sleep", lambda _seconds: None)

    out = llm_service._generate_with_ollama(
        query_type="general",
        transcript="hola",
        ocr_text="",
        urgency_level="low",
        recommended_action="descanso",
        context_summary="resumen",
        citations=[],
    )

    assert out is not None
    assert out["patient_friendly_answer"] == "ok"
    assert client.calls == 3


def test_llm_does_not_retry_non_retryable_http(monkeypatch) -> None:
    runtime = llm_service.get_llm_runtime()
    client = _AlwaysHTTP400LLMClient()
    monkeypatch.setenv("AI_LLM_RETRY_ATTEMPTS", "4")
    monkeypatch.setattr(runtime, "_get_llm_client", lambda: client)
    monkeypatch.setattr(runtime, "_sleep", lambda _seconds: None)

    out = llm_service._generate_with_ollama(
        query_type="general",
        transcript="hola",
        ocr_text="",
        urgency_level="low",
        recommended_action="descanso",
        context_summary="resumen",
        citations=[],
    )

    assert out is None
    assert client.calls == 1


def test_llm_circuit_breaker_opens_and_fast_fails(monkeypatch) -> None:
    runtime = llm_service.get_llm_runtime()
    llm_service.close_llm_client()
    client = _AlwaysHTTP503LLMClient()
    now = {"value": 100.0}
    events: list[str] = []

    monkeypatch.setenv("AI_LLM_CIRCUIT_BREAKER_ENABLED", "true")
    monkeypatch.setenv("AI_LLM_CIRCUIT_BREAKER_FAILURE_THRESHOLD", "2")
    monkeypatch.setenv("AI_LLM_CIRCUIT_BREAKER_COOLDOWN_SECONDS", "30")
    monkeypatch.setenv("AI_LLM_RETRY_ATTEMPTS", "1")
    monkeypatch.setattr(runtime, "_now", lambda: now["value"])
    monkeypatch.setattr(runtime, "_get_llm_client", lambda: client)
    monkeypatch.setattr(runtime, "_sleep", lambda _seconds: None)
    monkeypatch.setattr(runtime, "_breaker_metric", lambda event: events.append(event))

    out1 = llm_service._generate_with_ollama(
        query_type="general",
        transcript="hola",
        ocr_text="",
        urgency_level="low",
        recommended_action="descanso",
        context_summary="resumen",
        citations=[],
    )
    out2 = llm_service._generate_with_ollama(
        query_type="general",
        transcript="hola",
        ocr_text="",
        urgency_level="low",
        recommended_action="descanso",
        context_summary="resumen",
        citations=[],
    )
    out3 = llm_service._generate_with_ollama(
        query_type="general",
        transcript="hola",
        ocr_text="",
        urgency_level="low",
        recommended_action="descanso",
        context_summary="resumen",
        citations=[],
    )

    assert out1 is None
    assert out2 is None
    assert out3 is None
    assert client.calls == 2
    assert "open" in events
    assert "fast_fail" in events


def test_llm_circuit_breaker_allows_after_cooldown(monkeypatch) -> None:
    runtime = llm_service.get_llm_runtime()
    llm_service.close_llm_client()
    client = _AlwaysHTTP503LLMClient()
    now = {"value": 100.0}

    monkeypatch.setenv("AI_LLM_CIRCUIT_BREAKER_ENABLED", "true")
    monkeypatch.setenv("AI_LLM_CIRCUIT_BREAKER_FAILURE_THRESHOLD", "1")
    monkeypatch.setenv("AI_LLM_CIRCUIT_BREAKER_COOLDOWN_SECONDS", "10")
    monkeypatch.setenv("AI_LLM_RETRY_ATTEMPTS", "1")
    monkeypatch.setattr(runtime, "_now", lambda: now["value"])
    monkeypatch.setattr(runtime, "_get_llm_client", lambda: client)
    monkeypatch.setattr(runtime, "_sleep", lambda _seconds: None)

    first = llm_service._generate_with_ollama(
        query_type="general",
        transcript="hola",
        ocr_text="",
        urgency_level="low",
        recommended_action="descanso",
        context_summary="resumen",
        citations=[],
    )
    assert first is None
    assert client.calls == 1

    # Breaker is open now, should fast-fail.
    second = llm_service._generate_with_ollama(
        query_type="general",
        transcript="hola",
        ocr_text="",
        urgency_level="low",
        recommended_action="descanso",
        context_summary="resumen",
        citations=[],
    )
    assert second is None
    assert client.calls == 1

    # Cooldown elapsed, calls are allowed again.
    now["value"] = 111.0
    third = llm_service._generate_with_ollama(
        query_type="general",
        transcript="hola",
        ocr_text="",
        urgency_level="low",
        recommended_action="descanso",
        context_summary="resumen",
        citations=[],
    )
    assert third is None
    assert client.calls == 2


def test_llm_circuit_breaker_emits_close_on_success(monkeypatch) -> None:
    runtime = llm_service.get_llm_runtime()
    events: list[str] = []
    monkeypatch.setenv("AI_LLM_CIRCUIT_BREAKER_ENABLED", "true")
    monkeypatch.setattr(runtime, "_breaker_metric", lambda event: events.append(event))

    runtime.import_breaker_state(1, 123.0)
    runtime._breaker_on_success()

    assert "close" in events


def test_llm_retry_backoff_total_is_capped(monkeypatch) -> None:
    runtime = llm_service.get_llm_runtime()
    client = _AlwaysHTTP503LLMClient()
    sleeps: list[float] = []

    monkeypatch.setenv("AI_LLM_CIRCUIT_BREAKER_ENABLED", "false")
    monkeypatch.setenv("AI_LLM_RETRY_ATTEMPTS", "5")
    monkeypatch.setenv("AI_LLM_RETRY_BACKOFF_SECONDS", "0.2")
    monkeypatch.setenv("AI_LLM_RETRY_MAX_TOTAL_BACKOFF_SECONDS", "0.25")
    monkeypatch.setattr(runtime, "_get_llm_client", lambda: client)
    monkeypatch.setattr(runtime, "_sleep", lambda seconds: sleeps.append(seconds))

    out = llm_service._generate_with_ollama(
        query_type="general",
        transcript="hola",
        ocr_text="",
        urgency_level="low",
        recommended_action="descanso",
        context_summary="resumen",
        citations=[],
    )

    assert out is None
    assert client.calls == 5
    assert sum(sleeps) <= 0.250001


def test_llm_rejects_invalid_ollama_url_before_request(monkeypatch) -> None:
    runtime = llm_service.get_llm_runtime()
    client = _UnexpectedLLMClient()

    monkeypatch.setattr(runtime, "_get_llm_client", lambda: client)
    monkeypatch.setattr(
        llm_service,
        "get_llm_settings",
        lambda: llm_service.LLMConfig(
            enabled=True,
            provider="ollama",
            base_url="http://169.254.169.254:80",
            model="llama3.1:8b-instruct",
            api_key=None,
            timeout_seconds=20.0,
            retry_attempts=3,
            retry_backoff_seconds=0.15,
            retry_max_total_backoff_seconds=0.60,
            circuit_breaker_enabled=False,
            circuit_breaker_failure_threshold=5,
            circuit_breaker_cooldown_seconds=20.0,
            retry_sleep_enabled=False,
        ),
    )

    out = llm_service._generate_with_ollama(
        query_type="general",
        transcript="hola",
        ocr_text="",
        urgency_level="low",
        recommended_action="descanso",
        context_summary="resumen",
        citations=[],
    )

    assert out is None
    assert client.calls == 0


def test_llm_openai_compatible_provider_uses_chat_completions(monkeypatch) -> None:
    runtime = llm_service.get_llm_runtime()
    client = _OpenAICompatibleClient()

    monkeypatch.setattr(runtime, "_get_llm_client", lambda: client)
    monkeypatch.setattr(runtime, "_sleep", lambda _seconds: None)
    monkeypatch.setattr(
        llm_service,
        "get_llm_settings",
        lambda: llm_service.LLMConfig(
            enabled=True,
            provider="openai_compatible",
            base_url="https://api.openai.example/v1",
            model="gpt-4o-mini",
            api_key="secret-token",
            timeout_seconds=20.0,
            retry_attempts=2,
            retry_backoff_seconds=0.15,
            retry_max_total_backoff_seconds=0.60,
            circuit_breaker_enabled=False,
            circuit_breaker_failure_threshold=5,
            circuit_breaker_cooldown_seconds=20.0,
            retry_sleep_enabled=False,
        ),
    )

    out = llm_service._generate_with_provider(
        query_type="general",
        transcript="hola",
        ocr_text="",
        urgency_level="low",
        recommended_action="descanso",
        context_summary="resumen",
        citations=[],
    )

    assert out is not None
    assert out["patient_friendly_answer"] == "ok-openai"
    assert client.calls[0][0] == "https://api.openai.example/v1/chat/completions"
    assert client.calls[0][1]["model"] == "gpt-4o-mini"
    assert client.calls[0][2] == {"Authorization": "Bearer secret-token"}


def test_llm_gemini_provider_uses_generate_content(monkeypatch) -> None:
    runtime = llm_service.get_llm_runtime()
    client = _GeminiNativeClient()

    monkeypatch.setattr(runtime, "_get_llm_client", lambda: client)
    monkeypatch.setattr(runtime, "_sleep", lambda _seconds: None)
    monkeypatch.setenv("AI_LLM_GEMINI_MAX_OUTPUT_TOKENS", "900")
    monkeypatch.setattr(
        llm_service,
        "get_llm_settings",
        lambda: llm_service.LLMConfig(
            enabled=True,
            provider="gemini",
            base_url="https://generativelanguage.googleapis.com/v1beta",
            model="gemini-2.0-flash",
            api_key="gemini-secret",
            timeout_seconds=30.0,
            retry_attempts=2,
            retry_backoff_seconds=0.15,
            retry_max_total_backoff_seconds=0.60,
            circuit_breaker_enabled=False,
            circuit_breaker_failure_threshold=5,
            circuit_breaker_cooldown_seconds=20.0,
            retry_sleep_enabled=False,
        ),
    )

    out = llm_service._generate_with_provider(
        query_type="general",
        transcript="hola",
        ocr_text="",
        urgency_level="low",
        recommended_action="descanso",
        context_summary="resumen",
        citations=[],
    )

    assert out is not None
    assert out["patient_friendly_answer"] == "ok-gemini"
    assert client.calls[0][0] == (
        "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent"
    )
    assert client.calls[0][1]["generationConfig"]["responseMimeType"] == "application/json"
    assert client.calls[0][1]["generationConfig"]["maxOutputTokens"] == 900
    assert client.calls[0][2] == {"x-goog-api-key": "gemini-secret"}
