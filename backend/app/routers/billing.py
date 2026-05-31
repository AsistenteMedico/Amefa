from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict

from backend.app.services.billing_webhook_service import (
    extract_billing_profile_from_event,
    mark_webhook_event_processed,
    parse_event_payload,
    resolve_plan_from_webhook_event,
    verify_stripe_signature,
)
from backend.app.services.tenant_audit_log import append_tenant_audit_event
from backend.app.services.tenant_feature_flags import invalidate_tenant_feature_cache
from backend.app.services.tenant_billing_profile import get_tenant_billing_profile, set_tenant_billing_profile
from backend.app.services.tenant_plan_quota import get_top_tenants_usage, get_tenant_plan, set_tenant_plan
from backend.security.access_control import require_role

router = APIRouter(prefix="/billing", tags=["billing"])


class BillingWebhookResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str
    event_id: str


class TopTenantUsageItem(BaseModel):
    tenant_id: str
    usage_count: int


class TenantBillingProfileResponse(BaseModel):
    tenant_id: str
    provider: str
    customer_id: str | None = None
    subscription_id: str | None = None
    price_id: str | None = None
    status: str | None = None
    billing_plan: str | None = None
    updated_at: int


class TenantBillingReconciliationResponse(BaseModel):
    tenant_id: str
    current_plan: str
    billing_plan: str | None = None
    in_sync: bool
    provider: str | None = None
    status: str | None = None
    customer_id: str | None = None
    subscription_id: str | None = None


class TenantBillingReconciliationApplyResponse(BaseModel):
    tenant_id: str
    previous_plan: str
    applied_plan: str
    in_sync: bool


@router.post("/webhooks/stripe", response_model=BillingWebhookResponse)
async def stripe_webhook(request: Request) -> BillingWebhookResponse:
    raw_payload = await request.body()
    signature_header = request.headers.get("Stripe-Signature", "")
    if not verify_stripe_signature(raw_payload, signature_header):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid webhook signature")

    payload = parse_event_payload(raw_payload)
    if payload is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid webhook payload")

    event_id = str(payload.get("id") or "").strip()
    if not event_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing webhook event id")

    if not mark_webhook_event_processed(event_id):
        return BillingWebhookResponse(status="duplicate_ignored", event_id=event_id)

    resolved = resolve_plan_from_webhook_event(payload)
    if resolved is None:
        return BillingWebhookResponse(status="ignored_unmapped", event_id=event_id)

    tenant_id, target_plan = resolved
    profile = extract_billing_profile_from_event(payload)
    previous_plan = get_tenant_plan(tenant_id)
    set_tenant_plan(tenant_id, target_plan)
    invalidate_tenant_feature_cache(tenant_id)

    if profile is not None:
        set_tenant_billing_profile(
            tenant_id=tenant_id,
            provider=str(profile.get("provider") or "stripe"),
            customer_id=profile.get("customer_id"),
            subscription_id=profile.get("subscription_id"),
            price_id=profile.get("price_id"),
            status=profile.get("status"),
            billing_plan=profile.get("billing_plan"),
        )

    append_tenant_audit_event(
        tenant_id=tenant_id,
        actor_subject="stripe-webhook",
        actor_role="system",
        action="tenant_plan_set",
        resource="tenant.plan",
        before=previous_plan,
        after=target_plan,
    )

    return BillingWebhookResponse(status="processed", event_id=event_id)


@router.get("/tenants/top-usage", response_model=list[TopTenantUsageItem])
def billing_top_tenants_usage(
    limit: int = 10,
    modality: str | None = None,
    _: dict[str, Any] = Depends(require_role("admin")),
) -> list[TopTenantUsageItem]:
    rows = get_top_tenants_usage(limit=limit, modality=modality)
    return [TopTenantUsageItem(**item) for item in rows]


@router.get("/tenants/{tenant_id}/profile", response_model=TenantBillingProfileResponse)
def billing_tenant_profile(
    tenant_id: str,
    _: dict[str, Any] = Depends(require_role("admin")),
) -> TenantBillingProfileResponse:
    profile = get_tenant_billing_profile(tenant_id)
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant billing profile not found")
    return TenantBillingProfileResponse(**profile)


@router.get("/tenants/{tenant_id}/reconcile", response_model=TenantBillingReconciliationResponse)
def billing_tenant_reconcile(
    tenant_id: str,
    _: dict[str, Any] = Depends(require_role("admin")),
) -> TenantBillingReconciliationResponse:
    current_plan = get_tenant_plan(tenant_id)
    profile = get_tenant_billing_profile(tenant_id)
    if profile is None:
        return TenantBillingReconciliationResponse(
            tenant_id=tenant_id.strip().lower(),
            current_plan=current_plan,
            billing_plan=None,
            in_sync=False,
            provider=None,
            status=None,
            customer_id=None,
            subscription_id=None,
        )

    billing_plan = str(profile.get("billing_plan") or "").strip().lower() or None
    return TenantBillingReconciliationResponse(
        tenant_id=str(profile.get("tenant_id") or tenant_id).strip().lower(),
        current_plan=current_plan,
        billing_plan=billing_plan,
        in_sync=billing_plan == current_plan,
        provider=str(profile.get("provider") or "").strip().lower() or None,
        status=str(profile.get("status") or "").strip().lower() or None,
        customer_id=str(profile.get("customer_id") or "").strip() or None,
        subscription_id=str(profile.get("subscription_id") or "").strip() or None,
    )


@router.post("/tenants/{tenant_id}/reconcile/apply", response_model=TenantBillingReconciliationApplyResponse)
def billing_tenant_reconcile_apply(
    tenant_id: str,
    _: dict[str, Any] = Depends(require_role("admin")),
) -> TenantBillingReconciliationApplyResponse:
    normalized_tenant_id = tenant_id.strip().lower()
    profile = get_tenant_billing_profile(normalized_tenant_id)
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant billing profile not found")

    billing_plan = str(profile.get("billing_plan") or "").strip().lower()
    if not billing_plan:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Tenant billing profile has no billing_plan")

    previous_plan = get_tenant_plan(normalized_tenant_id)
    set_tenant_plan(normalized_tenant_id, billing_plan)
    invalidate_tenant_feature_cache(normalized_tenant_id)

    append_tenant_audit_event(
        tenant_id=normalized_tenant_id,
        actor_subject="admin-reconcile",
        actor_role="admin",
        action="tenant_plan_reconcile_apply",
        resource="tenant.plan",
        before=previous_plan,
        after=billing_plan,
    )

    return TenantBillingReconciliationApplyResponse(
        tenant_id=normalized_tenant_id,
        previous_plan=previous_plan,
        applied_plan=billing_plan,
        in_sync=True,
    )
