from starlette.requests import Request

from backend.security.rate_limit import _rate_limit_key_func


def _request(scope_overrides: dict | None = None) -> Request:
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/health",
        "headers": [],
        "query_string": b"",
        "server": ("testserver", 80),
        "scheme": "http",
    }
    if scope_overrides:
        scope.update(scope_overrides)
    return Request(scope)


def test_rate_limit_key_uses_forwarded_ip(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_TRUST_PROXY", "true")
    req = _request(
        {
            "headers": [(b"x-forwarded-for", b"203.0.113.10, 10.0.0.2")],
            "client": ("127.0.0.1", 12345),
        }
    )

    assert _rate_limit_key_func(req) == "203.0.113.10"


def test_rate_limit_key_falls_back_when_client_missing(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_TRUST_PROXY", "true")
    monkeypatch.setattr("backend.security.rate_limit.get_remote_address", lambda _: None)
    req = _request({"headers": []})

    assert _rate_limit_key_func(req) == "unknown-client"
