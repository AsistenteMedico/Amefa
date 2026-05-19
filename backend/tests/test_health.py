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
