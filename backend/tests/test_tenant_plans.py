from backend.app.services import tenant_audit_log, tenant_plan_quota


def test_admin_can_set_and_read_tenant_plan(client, auth_headers, monkeypatch) -> None:
    monkeypatch.setattr(tenant_plan_quota, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))
    monkeypatch.setattr(tenant_audit_log, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))

    set_response = client.put(
        "/tenant/plans/tenant-plan-a",
        json={"plan": "premium"},
        headers=auth_headers,
    )
    assert set_response.status_code == 200
    assert set_response.json()["plan"] == "premium"
    assert set_response.json()["per_minute_limit"] >= 1

    get_response = client.get("/tenant/plans/tenant-plan-a", headers=auth_headers)
    assert get_response.status_code == 200
    assert get_response.json()["plan"] == "premium"


def test_user_can_read_own_tenant_plan(client, make_auth_headers, monkeypatch) -> None:
    monkeypatch.setattr(tenant_plan_quota, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))
    monkeypatch.setattr(tenant_audit_log, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))
    tenant_plan_quota.set_tenant_plan("tenant-own", "free")

    user_headers = make_auth_headers("device-001", role="user", tenant_id="tenant-own")
    response = client.get("/tenant/plans/tenant-own", headers=user_headers)

    assert response.status_code == 200
    assert response.json()["tenant_id"] == "tenant-own"


def test_user_cannot_read_other_tenant_plan(client, make_auth_headers) -> None:
    user_headers = make_auth_headers("device-001", role="user", tenant_id="tenant-a")
    response = client.get("/tenant/plans/tenant-b", headers=user_headers)

    assert response.status_code == 403
    assert response.json()["detail"] == "Tenant access forbidden"


def test_admin_can_read_tenant_plan_audit(client, auth_headers, monkeypatch) -> None:
    monkeypatch.setattr(tenant_plan_quota, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))
    monkeypatch.setattr(tenant_audit_log, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))

    client.put(
        "/tenant/plans/tenant-audit",
        json={"plan": "premium"},
        headers=auth_headers,
    )
    audit_response = client.get("/tenant/plans/tenant-audit/audit", headers=auth_headers)

    assert audit_response.status_code == 200
    events = audit_response.json()
    assert isinstance(events, list)
    assert events
    assert events[0]["action"] == "tenant_plan_set"
    assert events[0]["resource"] == "tenant.plan"


def test_user_can_read_tenant_usage(client, make_auth_headers, monkeypatch) -> None:
    monkeypatch.setattr(tenant_plan_quota, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))
    tenant_plan_quota.set_tenant_plan("tenant-own", "free")
    tenant_plan_quota.check_and_consume_tenant_quota("tenant-own", "text")

    user_headers = make_auth_headers("device-001", role="user", tenant_id="tenant-own")
    usage_response = client.get("/tenant/plans/tenant-own/usage", headers=user_headers)

    assert usage_response.status_code == 200
    body = usage_response.json()
    assert body["tenant_id"] == "tenant-own"
    assert body["plan"] == "free"
    assert "text" in body["usage"]


def test_user_can_read_tenant_monetization_summary(client, make_auth_headers, monkeypatch) -> None:
    monkeypatch.setattr(tenant_plan_quota, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))
    tenant_plan_quota.set_tenant_plan("tenant-own", "premium")
    tenant_plan_quota.check_and_consume_tenant_quota("tenant-own", "audio")

    user_headers = make_auth_headers("device-001", role="user", tenant_id="tenant-own")
    response = client.get("/tenant/plans/tenant-own/summary", headers=user_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["tenant_id"] == "tenant-own"
    assert body["plan"] == "premium"
    assert "audio" in body["usage"]
    assert isinstance(body["features"], dict)
