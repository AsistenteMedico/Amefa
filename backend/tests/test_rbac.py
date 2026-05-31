import base64

from backend.security.jwt_handler import create_access_token, decode_token


def _audio_payload(device_id: str) -> dict[str, object]:
    return {
        "device_id": device_id,
        "timestamp": 1700000000,
        "sample_rate": 16000,
        "channels": 1,
        "audio_base64": base64.b64encode(b"\x00\x01" * 12000).decode(),
    }


def _consult_audio_payload(device_id: str) -> dict[str, object]:
    return {
        "device_id": device_id,
        "timestamp": 1700000000,
        "language": "es",
        "query_type": "symptoms",
        "audio_base64": base64.b64encode(b"\x00\x01" * 12000).decode(),
        "transcript_hint": "fiebre y dolor de garganta",
    }


def test_auth_token_issues_admin_role_for_allowlisted_subject(client, monkeypatch) -> None:
    monkeypatch.setenv("JWT_ADMIN_SUBJECTS", "ops-admin,metrics-admin")

    response = client.post("/auth/token", json={"subject": "ops-admin"})

    assert response.status_code == 200
    body = response.json()
    assert body["role"] == "admin"

    metrics = client.get("/metrics", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert metrics.status_code == 200


def test_auth_token_scopes_user_to_subject_device(client, monkeypatch) -> None:
    monkeypatch.delenv("JWT_ADMIN_SUBJECTS", raising=False)

    response = client.post("/auth/token", json={"subject": "device-scope-001"})

    assert response.status_code == 200
    payload = decode_token(response.json()["access_token"])
    assert payload["role"] == "user"
    assert payload["device_id"] == "device-scope-001"
    assert payload["tenant_id"] == "device-scope-001"


def test_legacy_token_without_role_claim_defaults_to_user(client, monkeypatch) -> None:
    monkeypatch.delenv("JWT_ADMIN_SUBJECTS", raising=False)
    token = create_access_token("legacy-user", role="user")

    metrics = client.get("/metrics", headers={"Authorization": f"Bearer {token}"})

    assert metrics.status_code == 403


def test_admin_token_uses_global_tenant_default() -> None:
    payload = decode_token(create_access_token("ops-admin", role="admin"))
    assert payload["tenant_id"] == "global"


def test_user_cannot_submit_audio_for_another_device(client, make_auth_headers) -> None:
    headers = make_auth_headers("device-owner", role="user")

    response = client.post("/audio", json=_audio_payload("device-other"), headers=headers)

    assert response.status_code == 403
    assert response.json()["detail"] == "Device access forbidden"


def test_admin_can_submit_audio_for_another_device(client, auth_headers) -> None:
    response = client.post("/audio", json=_audio_payload("device-other"), headers=auth_headers)

    assert response.status_code == 200
    assert response.json()["device_id"] == "device-other"


def test_user_can_only_fetch_own_consult(client, make_auth_headers, override_fresh_storage_container) -> None:
    override_fresh_storage_container()
    owner_headers = make_auth_headers("device-owner", role="user")
    intruder_headers = make_auth_headers("device-intruder", role="user")

    created = client.post("/consult/audio", json=_consult_audio_payload("device-owner"), headers=owner_headers)

    assert created.status_code == 200
    consult_id = created.json()["consult_id"]

    own_fetch = client.get(f"/consult/{consult_id}", headers=owner_headers)
    assert own_fetch.status_code == 200

    intruder_fetch = client.get(f"/consult/{consult_id}", headers=intruder_headers)
    assert intruder_fetch.status_code == 403
    assert intruder_fetch.json()["detail"] == "Tenant access forbidden"


def test_user_cannot_fetch_consult_from_other_tenant_with_same_device(
    client,
    make_auth_headers,
    override_fresh_storage_container,
) -> None:
    override_fresh_storage_container()
    owner_headers = make_auth_headers("device-owner", role="user", tenant_id="tenant-a")
    cross_tenant_headers = make_auth_headers("device-owner", role="user", tenant_id="tenant-b")

    created = client.post("/consult/audio", json=_consult_audio_payload("device-owner"), headers=owner_headers)
    assert created.status_code == 200
    consult_id = created.json()["consult_id"]

    forbidden_fetch = client.get(f"/consult/{consult_id}", headers=cross_tenant_headers)
    assert forbidden_fetch.status_code == 403
    assert forbidden_fetch.json()["detail"] == "Tenant access forbidden"