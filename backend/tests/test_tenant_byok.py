from typing import Any

from backend.app.services import tenant_audit_log, tenant_byok_service, tenant_feature_flags, tenant_plan_quota
from backend.app.services.llm_service import get_llm_settings


class CaptureApiKeyRuntime:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def generate_structured_clinical_response(
        self,
        *,
        query_type: str,
        transcript: str,
        ocr_text: str,
        urgency_level: str,
        recommended_action: str,
        context_summary: str,
        citations: list[str],
    ) -> dict[str, Any]:
        cfg = get_llm_settings()
        self.calls.append(
            {
                "api_key": cfg.api_key,
                "provider": cfg.provider,
                "query_type": query_type,
            }
        )
        return {
            "patient_friendly_answer": "tenant-byok-ok",
            "clinical_summary": "tenant-byok-summary",
            "red_flags": [],
            "next_steps": [],
            "confidence": "0.91",
        }


def _text_payload() -> dict[str, Any]:
    return {
        "device_id": "device-tenant-byok",
        "timestamp": 1700000000,
        "language": "es",
        "query_type": "general",
        "text": "Tengo dolor de cabeza leve",
        "context_hint": "Sin alergias conocidas",
    }


def test_admin_can_set_and_read_tenant_byok_profile(client, auth_headers, monkeypatch) -> None:
    monkeypatch.setenv("TENANT_BYOK_MASTER_KEY", "tenant-byok-master-secret")
    monkeypatch.setattr(tenant_plan_quota, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))
    monkeypatch.setattr(tenant_feature_flags, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))
    monkeypatch.setattr(tenant_byok_service, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))
    monkeypatch.setattr(tenant_audit_log, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))

    tenant_plan_quota.set_tenant_plan("tenant-enterprise", "enterprise")
    put_response = client.put(
        "/tenant/byok/tenant-enterprise/llm",
        json={"api_key": "sk-enterprise-tenant-key", "provider": "openai_compatible"},
        headers=auth_headers,
    )
    assert put_response.status_code == 200
    assert put_response.json()["configured"] is True
    assert put_response.json()["api_key_hint"] == "****-key"

    get_response = client.get("/tenant/byok/tenant-enterprise/llm", headers=auth_headers)
    assert get_response.status_code == 200
    body = get_response.json()
    assert body["tenant_id"] == "tenant-enterprise"
    assert body["configured"] is True
    assert body["feature_enabled"] is True


def test_admin_cannot_set_tenant_byok_when_feature_disabled(client, auth_headers, monkeypatch) -> None:
    monkeypatch.setenv("TENANT_BYOK_MASTER_KEY", "tenant-byok-master-secret")
    monkeypatch.setattr(tenant_plan_quota, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))
    monkeypatch.setattr(tenant_feature_flags, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))
    monkeypatch.setattr(tenant_byok_service, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))

    tenant_plan_quota.set_tenant_plan("tenant-premium", "premium")
    response = client.put(
        "/tenant/byok/tenant-premium/llm",
        json={"api_key": "sk-premium-key", "provider": "openai_compatible"},
        headers=auth_headers,
    )
    assert response.status_code == 403
    assert "Feature 'byok' disabled" in response.json()["detail"]


def test_consult_text_uses_tenant_byok_api_key(
    client,
    override_llm_runtime,
    make_auth_headers,
    monkeypatch,
) -> None:
    monkeypatch.setenv("TENANT_BYOK_MASTER_KEY", "tenant-byok-master-secret")
    monkeypatch.setattr(tenant_plan_quota, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))
    monkeypatch.setattr(tenant_feature_flags, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))
    monkeypatch.setattr(tenant_byok_service, "_require_redis", lambda: (_ for _ in ()).throw(RuntimeError("no redis")))

    tenant_plan_quota.set_tenant_plan("tenant-byok-runtime", "enterprise")
    tenant_byok_service.set_tenant_llm_api_key(
        "tenant-byok-runtime",
        provider=get_llm_settings().provider,
        api_key="sk-tenant-runtime-key",
    )

    runtime = CaptureApiKeyRuntime()
    override_llm_runtime(runtime)
    headers = make_auth_headers("device-tenant-byok", role="user", tenant_id="tenant-byok-runtime")
    response = client.post("/consult/text", json=_text_payload(), headers=headers)

    assert response.status_code == 200
    assert runtime.calls
    assert runtime.calls[-1]["api_key"] == "sk-tenant-runtime-key"