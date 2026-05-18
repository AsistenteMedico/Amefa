from backend.security.jwt_handler import create_access_token


def test_health_endpoint(client) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_metrics_requires_jwt(client) -> None:
    response = client.get("/metrics")
    assert response.status_code == 401


def test_metrics_endpoint_with_jwt(client) -> None:
    token = create_access_token("metrics-test")
    response = client.get("/metrics", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert "http_requests_total" in response.text
