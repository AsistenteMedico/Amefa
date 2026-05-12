import os

from fastapi.testclient import TestClient

os.environ.setdefault("JWT_SECRET", "TEST_SECRET")
os.environ.setdefault("JWT_PREVIOUS_SECRET", "TEST_PREVIOUS_SECRET")
os.environ.setdefault("OTEL_ENABLED", "false")

from backend.app.main import app
from backend.security.jwt_handler import create_access_token



client = TestClient(app)


def test_health_endpoint() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_metrics_endpoint() -> None:
    # /metrics now requires JWT auth (security fix)
    token = create_access_token("test-device")
    response = client.get("/metrics", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert "http_requests_total" in response.text


def test_metrics_endpoint_unauthorized() -> None:
    # /metrics without token should return 401
    response = client.get("/metrics")
    assert response.status_code == 401
