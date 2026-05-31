import logging
from dataclasses import replace

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.runtime.container import AppContainer, get_app_container
from backend.app.services import tenant_audit_log
from backend.security.jwt_handler import create_access_token


def test_health_endpoint(client) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_health_endpoint_is_not_rate_limited(client) -> None:
    for _ in range(80):
        response = client.get("/health")
        assert response.status_code == 200


def test_metrics_requires_jwt(client) -> None:
    response = client.get("/metrics")
    assert response.status_code == 401


def test_internal_metrics_endpoint_is_available_without_jwt(client) -> None:
    response = client.get("/metrics/internal")
    assert response.status_code == 200
    assert "http_requests_total" in response.text


def test_metrics_forbids_user_role(client) -> None:
    token = create_access_token("metrics-test", role="user")
    response = client.get("/metrics", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403


def test_metrics_endpoint_with_admin_jwt(client) -> None:
    token = create_access_token("metrics-test", role="admin")
    response = client.get("/metrics", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert "http_requests_total" in response.text


def test_llm_probe_requires_jwt(client) -> None:
    response = client.post("/health/llm-probe", json={"prompt": "ping"})
    assert response.status_code == 401


def test_llm_probe_forbids_user_role(client) -> None:
    token = create_access_token("probe-test", role="user")
    response = client.post(
        "/health/llm-probe",
        json={"prompt": "ping"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403


def test_llm_probe_with_admin_jwt_uses_runtime(client, auth_headers, fake_llm_runtime, override_app_container) -> None:
    current = get_app_container()
    cfg = replace(current.config, llm=replace(current.config.llm, enabled=True, api_key="test-key"))
    runtime = fake_llm_runtime(
        {
            "patient_friendly_answer": "probe-ok",
            "clinical_summary": "probe",
            "red_flags": [],
            "next_steps": [],
            "confidence": "0.99",
        }
    )
    override_app_container(AppContainer(config=cfg, storage=current.storage, llm_runtime=runtime))

    response = client.post(
        "/health/llm-probe",
        json={"prompt": "responde breve"},
        headers=auth_headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["provider"]
    assert body["model"]
    assert body["confidence"] == "0.99"
    assert body["answer_excerpt"] == "probe-ok"
    assert "answer_excerpt" in body
    assert len(body["answer_excerpt"]) <= 220


def test_llm_probe_writes_sanitized_audit_event(
    client,
    auth_headers,
    fake_llm_runtime,
    override_app_container,
    monkeypatch,
) -> None:
    monkeypatch.setattr(tenant_audit_log, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))

    current = get_app_container()
    cfg = replace(current.config, llm=replace(current.config.llm, enabled=True, api_key="test-key"))
    runtime = fake_llm_runtime(
        {
            "patient_friendly_answer": "probe-audit-ok",
            "clinical_summary": "probe",
            "red_flags": [],
            "next_steps": [],
            "confidence": "0.88",
        }
    )
    override_app_container(AppContainer(config=cfg, storage=current.storage, llm_runtime=runtime))

    response = client.post(
        "/health/llm-probe",
        json={"prompt": "auditar llamada de prueba"},
        headers=auth_headers,
    )
    assert response.status_code == 200

    events = tenant_audit_log.get_tenant_audit_events("global", limit=20)
    matching = [event for event in events if str(event.get("action") or "") == "health_llm_probe"]
    assert matching
    latest = matching[0]
    assert latest["resource"] == "health.llm-probe"
    assert "api_key" not in str(latest)


def test_llm_probe_exports_prometheus_metric(
    client,
    auth_headers,
    fake_llm_runtime,
    override_app_container,
) -> None:
    current = get_app_container()
    cfg = replace(current.config, llm=replace(current.config.llm, enabled=True, api_key="test-key"))
    runtime = fake_llm_runtime(
        {
            "patient_friendly_answer": "probe-metric-ok",
            "clinical_summary": "probe",
            "red_flags": [],
            "next_steps": [],
            "confidence": "0.77",
        }
    )
    override_app_container(AppContainer(config=cfg, storage=current.storage, llm_runtime=runtime))

    probe_response = client.post(
        "/health/llm-probe",
        json={"prompt": "validar metrica"},
        headers=auth_headers,
    )
    assert probe_response.status_code == 200

    metrics_response = client.get("/metrics/internal")
    assert metrics_response.status_code == 200
    assert "llm_probe_events_total" in metrics_response.text


def test_unhandled_exceptions_are_logged_as_error(caplog) -> None:
    route_path = "/__test__/boom"

    def _boom() -> None:
        raise RuntimeError("boom")

    app.add_api_route(route_path, _boom, methods=["GET"])

    try:
        with caplog.at_level(logging.ERROR):
            with TestClient(app, raise_server_exceptions=False) as local_client:
                response = local_client.get(route_path, headers={"X-Request-ID": "req-500"})

        assert response.status_code == 500
        assert response.json() == {"detail": "Internal server error"}
        assert response.headers["X-Request-ID"] == "req-500"

        matching = [record for record in caplog.records if record.name == "backend.error"]
        assert matching
        record = matching[-1]
        assert record.levelno == logging.ERROR
        assert record.getMessage() == "Unhandled exception"
        assert getattr(record, "request_id", None) == "req-500"
        assert getattr(record, "method", None) == "GET"
        assert getattr(record, "path", None) == route_path
        assert getattr(record, "status_code", None) == 500
    finally:
        app.router.routes.pop()
