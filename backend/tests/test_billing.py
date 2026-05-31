import hashlib
import hmac
import json
import time

from backend.app.services import (
    billing_webhook_service,
    tenant_audit_log,
    tenant_billing_profile,
    tenant_feature_flags,
    tenant_plan_quota,
)


def _stripe_signature(payload_bytes: bytes, secret: str, timestamp: int) -> str:
    signed = f"{timestamp}.{payload_bytes.decode('utf-8')}".encode("utf-8")
    digest = hmac.new(secret.encode("utf-8"), signed, hashlib.sha256).hexdigest()
    return f"t={timestamp},v1={digest}"


def test_stripe_webhook_updates_tenant_plan_and_is_idempotent(client, auth_headers, monkeypatch) -> None:
    monkeypatch.setenv("BILLING_WEBHOOK_SECRET", "whsec_test")
    monkeypatch.setenv("BILLING_PRICE_PLAN_MAP", "price_premium:premium")
    monkeypatch.setattr(billing_webhook_service, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))
    monkeypatch.setattr(tenant_plan_quota, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))
    monkeypatch.setattr(tenant_feature_flags, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))
    monkeypatch.setattr(tenant_audit_log, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))
    monkeypatch.setattr(tenant_billing_profile, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))

    payload = {
        "id": "evt_test_1",
        "type": "customer.subscription.updated",
        "data": {
            "object": {
                "id": "sub_test_123",
                "customer": "cus_test_123",
                "status": "active",
                "metadata": {"tenant_id": "tenant-billing"},
                "items": {
                    "data": [
                        {
                            "price": {"id": "price_premium"},
                        }
                    ]
                },
            }
        },
    }
    payload_bytes = json.dumps(payload).encode("utf-8")
    signature = _stripe_signature(payload_bytes, "whsec_test", int(time.time()))

    first = client.post(
        "/billing/webhooks/stripe",
        content=payload_bytes,
        headers={"Stripe-Signature": signature, "Content-Type": "application/json"},
    )
    assert first.status_code == 200
    assert first.json()["status"] == "processed"

    # Plan should have been updated from webhook mapping.
    get_plan = client.get("/tenant/plans/tenant-billing", headers=auth_headers)
    assert get_plan.status_code == 200
    assert get_plan.json()["plan"] == "premium"

    second = client.post(
        "/billing/webhooks/stripe",
        content=payload_bytes,
        headers={"Stripe-Signature": signature, "Content-Type": "application/json"},
    )
    assert second.status_code == 200
    assert second.json()["status"] == "duplicate_ignored"

    profile_response = client.get("/billing/tenants/tenant-billing/profile", headers=auth_headers)
    assert profile_response.status_code == 200
    profile = profile_response.json()
    assert profile["customer_id"] == "cus_test_123"
    assert profile["subscription_id"] == "sub_test_123"
    assert profile["billing_plan"] == "premium"

    reconcile_response = client.get("/billing/tenants/tenant-billing/reconcile", headers=auth_headers)
    assert reconcile_response.status_code == 200
    reconcile = reconcile_response.json()
    assert reconcile["current_plan"] == "premium"
    assert reconcile["billing_plan"] == "premium"
    assert reconcile["in_sync"] is True


def test_stripe_webhook_rejects_invalid_signature(client, monkeypatch) -> None:
    monkeypatch.setenv("BILLING_WEBHOOK_SECRET", "whsec_test")

    payload_bytes = b'{"id":"evt_invalid"}'
    response = client.post(
        "/billing/webhooks/stripe",
        content=payload_bytes,
        headers={"Stripe-Signature": "t=1,v1=bad", "Content-Type": "application/json"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid webhook signature"


def test_billing_top_tenants_usage_returns_ranked_rows(client, auth_headers, monkeypatch) -> None:
    monkeypatch.setattr(tenant_plan_quota, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))

    tenant_plan_quota.record_tenant_usage_event("tenant-a", "text", amount=3)
    tenant_plan_quota.record_tenant_usage_event("tenant-b", "text", amount=5)

    response = client.get("/billing/tenants/top-usage?limit=2&modality=text", headers=auth_headers)
    assert response.status_code == 200
    rows = response.json()
    assert len(rows) == 2
    assert rows[0]["tenant_id"] == "tenant-b"
    assert rows[0]["usage_count"] >= rows[1]["usage_count"]


def test_billing_reconcile_reports_out_of_sync_when_profile_and_plan_diverge(client, auth_headers, monkeypatch) -> None:
    monkeypatch.setattr(tenant_plan_quota, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))
    monkeypatch.setattr(tenant_billing_profile, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))

    tenant_plan_quota.set_tenant_plan("tenant-mismatch", "free")
    tenant_billing_profile.set_tenant_billing_profile(
        "tenant-mismatch",
        provider="stripe",
        customer_id="cus_mismatch",
        subscription_id="sub_mismatch",
        price_id="price_premium",
        status="active",
        billing_plan="premium",
    )

    response = client.get("/billing/tenants/tenant-mismatch/reconcile", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["current_plan"] == "free"
    assert body["billing_plan"] == "premium"
    assert body["in_sync"] is False


def test_billing_reconcile_apply_syncs_plan_from_profile(client, auth_headers, monkeypatch) -> None:
    monkeypatch.setattr(tenant_plan_quota, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))
    monkeypatch.setattr(tenant_billing_profile, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))
    monkeypatch.setattr(tenant_feature_flags, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))
    monkeypatch.setattr(tenant_audit_log, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))

    tenant_plan_quota.set_tenant_plan("tenant-repair", "free")
    tenant_billing_profile.set_tenant_billing_profile(
        "tenant-repair",
        provider="stripe",
        customer_id="cus_repair",
        subscription_id="sub_repair",
        price_id="price_premium",
        status="active",
        billing_plan="premium",
    )

    response = client.post("/billing/tenants/tenant-repair/reconcile/apply", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["previous_plan"] == "free"
    assert body["applied_plan"] == "premium"
    assert body["in_sync"] is True

    check = client.get("/billing/tenants/tenant-repair/reconcile", headers=auth_headers)
    assert check.status_code == 200
    assert check.json()["current_plan"] == "premium"
    assert check.json()["in_sync"] is True
