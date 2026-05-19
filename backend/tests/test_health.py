import logging

from fastapi.testclient import TestClient

from backend.app.main import app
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
