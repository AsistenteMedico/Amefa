from backend.app.services import tenant_feature_flags
from backend.app.services import tenant_audit_log, tenant_plan_quota


def test_admin_can_set_and_read_tenant_feature(client, auth_headers, monkeypatch) -> None:
    monkeypatch.setattr(tenant_feature_flags, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))
    monkeypatch.setattr(tenant_audit_log, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))

    set_response = client.put(
        "/tenant/features/tenant-demo/async_consult",
        json={"enabled": False},
        headers=auth_headers,
    )
    assert set_response.status_code == 200
    assert set_response.json()["features"]["async_consult"] is False

    get_response = client.get("/tenant/features/tenant-demo", headers=auth_headers)
    assert get_response.status_code == 200
    assert get_response.json()["features"]["async_consult"] is False


def test_user_can_read_own_tenant_features(client, make_auth_headers, monkeypatch) -> None:
    monkeypatch.setattr(tenant_feature_flags, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))
    monkeypatch.setattr(tenant_audit_log, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))
    tenant_feature_flags.set_tenant_feature("tenant-own", "async_consult", True)

    user_headers = make_auth_headers("device-001", role="user", tenant_id="tenant-own")
    response = client.get("/tenant/features/tenant-own", headers=user_headers)

    assert response.status_code == 200
    assert response.json()["tenant_id"] == "tenant-own"


def test_user_cannot_read_other_tenant_features(client, make_auth_headers) -> None:
    user_headers = make_auth_headers("device-001", role="user", tenant_id="tenant-a")
    response = client.get("/tenant/features/tenant-b", headers=user_headers)

    assert response.status_code == 403
    assert response.json()["detail"] == "Tenant access forbidden"


def test_admin_can_read_tenant_feature_audit(client, auth_headers, monkeypatch) -> None:
    monkeypatch.setattr(tenant_feature_flags, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))
    monkeypatch.setattr(tenant_audit_log, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))

    client.put(
        "/tenant/features/tenant-audit/async_consult",
        json={"enabled": False},
        headers=auth_headers,
    )

    audit_response = client.get("/tenant/features/tenant-audit/audit", headers=auth_headers)
    assert audit_response.status_code == 200
    events = audit_response.json()
    assert isinstance(events, list)
    assert events
    assert events[0]["action"] == "tenant_feature_set"
    assert events[0]["resource"] == "tenant.features.async_consult"


def test_user_cannot_read_tenant_feature_audit(client, make_auth_headers) -> None:
    user_headers = make_auth_headers("device-001", role="user", tenant_id="tenant-own")
    response = client.get("/tenant/features/tenant-own/audit", headers=user_headers)
    assert response.status_code == 403
    assert response.json()["detail"] == "Insufficient permissions"


def test_features_default_from_plan_after_plan_change(client, auth_headers, monkeypatch) -> None:
    monkeypatch.setattr(tenant_feature_flags, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))
    monkeypatch.setattr(tenant_audit_log, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))
    monkeypatch.setattr(tenant_plan_quota, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))

    update_plan_response = client.put(
        "/tenant/plans/tenant-plan-feature",
        json={"plan": "enterprise"},
        headers=auth_headers,
    )
    assert update_plan_response.status_code == 200

    features_response = client.get("/tenant/features/tenant-plan-feature", headers=auth_headers)
    assert features_response.status_code == 200
    features = features_response.json()["features"]
    assert features["white_label"] is True
    assert features["byok"] is True
