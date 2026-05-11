import httpx

from backend.app.services import tts_service


class _FakeResponse:
    def __init__(self, *, status_code: int = 200, content: bytes = b"wav") -> None:
        self.status_code = status_code
        self.content = content

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            request = httpx.Request("POST", "http://tts:8880/v1/audio/speech")
            response = httpx.Response(self.status_code, request=request)
            raise httpx.HTTPStatusError("http error", request=request, response=response)


class _FakeClientOK:
    def get(self, _url: str, timeout: float | None = None):
        return _FakeResponse(status_code=200, content=b"{}")

    def post(self, _url: str, json: dict):
        return _FakeResponse(status_code=200, content=b"audio-bytes")


class _FakeClientHTTPError:
    def get(self, _url: str, timeout: float | None = None):
        return _FakeResponse(status_code=503, content=b"")

    def post(self, _url: str, json: dict):
        return _FakeResponse(status_code=503, content=b"")


class _FakeClientRequestError:
    def get(self, _url: str, timeout: float | None = None):
        req = httpx.Request("GET", "http://tts:8880/v1/models")
        raise httpx.RequestError("network error", request=req)

    def post(self, _url: str, json: dict):
        req = httpx.Request("POST", "http://tts:8880/v1/audio/speech")
        raise httpx.RequestError("network error", request=req)


class _TransientThenSuccessTTSClient:
    def __init__(self, failures: int) -> None:
        self.calls = 0
        self.failures = failures

    def get(self, _url: str, timeout: float | None = None):
        return _FakeResponse(status_code=200, content=b"{}")

    def post(self, _url: str, json: dict):
        self.calls += 1
        if self.calls <= self.failures:
            return _FakeResponse(status_code=503, content=b"")
        return _FakeResponse(status_code=200, content=b"audio-bytes")


class _AlwaysHTTP400TTSClient:
    def __init__(self) -> None:
        self.calls = 0

    def get(self, _url: str, timeout: float | None = None):
        return _FakeResponse(status_code=200, content=b"{}")

    def post(self, _url: str, json: dict):
        self.calls += 1
        return _FakeResponse(status_code=400, content=b"")


class _AlwaysHTTP503TTSClient:
    def __init__(self) -> None:
        self.calls = 0

    def get(self, _url: str, timeout: float | None = None):
        return _FakeResponse(status_code=503, content=b"")

    def post(self, _url: str, json: dict):
        self.calls += 1
        return _FakeResponse(status_code=503, content=b"")


def test_synthesize_speech_returns_empty_when_disabled(monkeypatch) -> None:
    monkeypatch.setenv("AI_TTS_ENABLED", "false")
    assert tts_service.synthesize_speech("hola") == b""


def test_synthesize_speech_returns_audio_when_enabled(monkeypatch) -> None:
    monkeypatch.setenv("AI_TTS_ENABLED", "true")
    monkeypatch.setattr(tts_service, "_get_tts_client", lambda: _FakeClientOK())

    audio = tts_service.synthesize_speech("hola paciente", language="es")
    assert audio == b"audio-bytes"


def test_synthesize_speech_returns_empty_on_http_error(monkeypatch) -> None:
    monkeypatch.setenv("AI_TTS_ENABLED", "true")
    monkeypatch.setattr(tts_service, "_get_tts_client", lambda: _FakeClientHTTPError())

    assert tts_service.synthesize_speech("hola", language="es") == b""


def test_synthesize_speech_returns_empty_on_request_error(monkeypatch) -> None:
    monkeypatch.setenv("AI_TTS_ENABLED", "true")
    monkeypatch.setattr(tts_service, "_get_tts_client", lambda: _FakeClientRequestError())

    assert tts_service.synthesize_speech("hola", language="es") == b""


def test_preload_tts_client_does_not_raise_on_network_failure(monkeypatch) -> None:
    monkeypatch.setenv("AI_TTS_ENABLED", "true")
    monkeypatch.setattr(tts_service, "_get_tts_client", lambda: _FakeClientRequestError())

    # Should fail gracefully and only log warning.
    tts_service.preload_tts_client()


def test_tts_retries_transient_http_and_then_succeeds(monkeypatch) -> None:
    client = _TransientThenSuccessTTSClient(failures=2)
    monkeypatch.setenv("AI_TTS_ENABLED", "true")
    monkeypatch.setenv("AI_TTS_RETRY_ATTEMPTS", "3")
    monkeypatch.setattr(tts_service, "_get_tts_client", lambda: client)
    monkeypatch.setattr(tts_service, "_tts_sleep", lambda _seconds: None)

    out = tts_service.synthesize_speech("hola", language="es")
    assert out == b"audio-bytes"
    assert client.calls == 3


def test_tts_does_not_retry_non_retryable_http(monkeypatch) -> None:
    client = _AlwaysHTTP400TTSClient()
    monkeypatch.setenv("AI_TTS_ENABLED", "true")
    monkeypatch.setenv("AI_TTS_RETRY_ATTEMPTS", "4")
    monkeypatch.setattr(tts_service, "_get_tts_client", lambda: client)
    monkeypatch.setattr(tts_service, "_tts_sleep", lambda _seconds: None)

    out = tts_service.synthesize_speech("hola", language="es")
    assert out == b""
    assert client.calls == 1


def test_tts_circuit_breaker_opens_and_fast_fails(monkeypatch) -> None:
    tts_service.close_tts_client()
    client = _AlwaysHTTP503TTSClient()
    now = {"value": 100.0}
    events: list[str] = []

    monkeypatch.setenv("AI_TTS_ENABLED", "true")
    monkeypatch.setenv("AI_TTS_CIRCUIT_BREAKER_ENABLED", "true")
    monkeypatch.setenv("AI_TTS_CIRCUIT_BREAKER_FAILURE_THRESHOLD", "2")
    monkeypatch.setenv("AI_TTS_CIRCUIT_BREAKER_COOLDOWN_SECONDS", "30")
    monkeypatch.setenv("AI_TTS_RETRY_ATTEMPTS", "1")
    monkeypatch.setattr(tts_service, "_tts_now", lambda: now["value"])
    monkeypatch.setattr(tts_service, "_get_tts_client", lambda: client)
    monkeypatch.setattr(tts_service, "_tts_sleep", lambda _seconds: None)
    monkeypatch.setattr(tts_service, "_tts_breaker_metric", lambda event: events.append(event))

    out1 = tts_service.synthesize_speech("hola", language="es")
    out2 = tts_service.synthesize_speech("hola", language="es")
    out3 = tts_service.synthesize_speech("hola", language="es")

    assert out1 == b""
    assert out2 == b""
    assert out3 == b""
    assert client.calls == 2
    assert "open" in events
    assert "fast_fail" in events


def test_tts_circuit_breaker_allows_after_cooldown(monkeypatch) -> None:
    tts_service.close_tts_client()
    client = _AlwaysHTTP503TTSClient()
    now = {"value": 100.0}

    monkeypatch.setenv("AI_TTS_ENABLED", "true")
    monkeypatch.setenv("AI_TTS_CIRCUIT_BREAKER_ENABLED", "true")
    monkeypatch.setenv("AI_TTS_CIRCUIT_BREAKER_FAILURE_THRESHOLD", "1")
    monkeypatch.setenv("AI_TTS_CIRCUIT_BREAKER_COOLDOWN_SECONDS", "10")
    monkeypatch.setenv("AI_TTS_RETRY_ATTEMPTS", "1")
    monkeypatch.setattr(tts_service, "_tts_now", lambda: now["value"])
    monkeypatch.setattr(tts_service, "_get_tts_client", lambda: client)
    monkeypatch.setattr(tts_service, "_tts_sleep", lambda _seconds: None)

    first = tts_service.synthesize_speech("hola", language="es")
    assert first == b""
    assert client.calls == 1

    second = tts_service.synthesize_speech("hola", language="es")
    assert second == b""
    assert client.calls == 1

    now["value"] = 111.0
    third = tts_service.synthesize_speech("hola", language="es")
    assert third == b""
    assert client.calls == 2


def test_tts_circuit_breaker_emits_close_on_success(monkeypatch) -> None:
    events: list[str] = []
    monkeypatch.setenv("AI_TTS_CIRCUIT_BREAKER_ENABLED", "true")
    monkeypatch.setattr(tts_service, "_tts_breaker_metric", lambda event: events.append(event))

    tts_service._tts_breaker_failure_count = 1
    tts_service._tts_breaker_open_until = 123.0
    tts_service._tts_breaker_on_success()

    assert "close" in events


def test_tts_retry_backoff_total_is_capped(monkeypatch) -> None:
    client = _AlwaysHTTP503TTSClient()
    sleeps: list[float] = []

    monkeypatch.setenv("AI_TTS_ENABLED", "true")
    monkeypatch.setenv("AI_TTS_CIRCUIT_BREAKER_ENABLED", "false")
    monkeypatch.setenv("AI_TTS_RETRY_ATTEMPTS", "5")
    monkeypatch.setenv("AI_TTS_RETRY_BACKOFF_SECONDS", "0.2")
    monkeypatch.setenv("AI_TTS_RETRY_MAX_TOTAL_BACKOFF_SECONDS", "0.25")
    monkeypatch.setattr(tts_service, "_get_tts_client", lambda: client)
    monkeypatch.setattr(tts_service, "_tts_sleep", lambda seconds: sleeps.append(seconds))

    out = tts_service.synthesize_speech("hola", language="es")

    assert out == b""
    assert client.calls == 5
    assert sum(sleeps) <= 0.250001
