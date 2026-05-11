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
    client = _TransientThenSuccessLLMClient(failures=2)
    monkeypatch.setenv("AI_LLM_RETRY_ATTEMPTS", "3")
    monkeypatch.setattr(llm_service, "_get_llm_client", lambda: client)
    monkeypatch.setattr(llm_service, "_llm_sleep", lambda _seconds: None)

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
    client = _AlwaysHTTP400LLMClient()
    monkeypatch.setenv("AI_LLM_RETRY_ATTEMPTS", "4")
    monkeypatch.setattr(llm_service, "_get_llm_client", lambda: client)
    monkeypatch.setattr(llm_service, "_llm_sleep", lambda _seconds: None)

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
