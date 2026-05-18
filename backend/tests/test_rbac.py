from backend.security.jwt_handler import create_access_token


def test_auth_token_issues_admin_role_for_allowlisted_subject(client, monkeypatch) -> None:
    monkeypatch.setenv("JWT_ADMIN_SUBJECTS", "ops-admin,metrics-admin")

    response = client.post("/auth/token", json={"subject": "ops-admin"})

    assert response.status_code == 200
    body = response.json()
    assert body["role"] == "admin"

    metrics = client.get("/metrics", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert metrics.status_code == 200


def test_legacy_token_without_role_claim_defaults_to_user(client, monkeypatch) -> None:
    monkeypatch.delenv("JWT_ADMIN_SUBJECTS", raising=False)
    token = create_access_token("legacy-user", role="user")

    metrics = client.get("/metrics", headers={"Authorization": f"Bearer {token}"})

    assert metrics.status_code == 403