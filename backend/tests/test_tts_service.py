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
