from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict

from backend.app.services.tenant_audit_log import append_tenant_audit_event, get_tenant_audit_events
from backend.app.services.tenant_feature_flags import get_tenant_features, invalidate_tenant_feature_cache
from backend.app.services.tenant_plan_quota import (
    get_plan_limits,
    get_tenant_plan,
    get_tenant_quota_usage,
    set_tenant_plan,
)
from backend.security.access_control import ensure_tenant_access, require_jwt, require_role

router = APIRouter(prefix="/tenant/plans", tags=["tenant-plans"])


class TenantPlanUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    plan: str


class TenantPlanResponse(BaseModel):
    tenant_id: str
    plan: str
    per_minute_limit: int
    per_day_limit: int


class TenantPlanAuditEvent(BaseModel):
    timestamp: int
    tenant_id: str
    actor_subject: str
    actor_role: str
    action: str
    resource: str
    before: str | None = None
    after: str | None = None


class TenantQuotaUsageItem(BaseModel):
    used_minute: int
    used_day: int
    remaining_minute: int
    remaining_day: int


class TenantQuotaUsageResponse(BaseModel):
    tenant_id: str
    plan: str
    per_minute_limit: int
    per_day_limit: int
    usage: dict[str, TenantQuotaUsageItem]


class TenantMonetizationSummaryResponse(BaseModel):
    tenant_id: str
    plan: str
    per_minute_limit: int
    per_day_limit: int
    usage: dict[str, TenantQuotaUsageItem]
    features: dict[str, bool]


def _normalize_tenant_id(tenant_id: str) -> str:
    normalized = tenant_id.strip().lower()
    if len(normalized) < 3 or len(normalized) > 64:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid tenant_id length",
        )
    return normalized


@router.get("/{tenant_id}", response_model=TenantPlanResponse)
def tenant_plan_get(
    tenant_id: str,
    token: dict[str, Any] = Depends(require_jwt),
) -> TenantPlanResponse:
    normalized_tenant_id = _normalize_tenant_id(tenant_id)
    ensure_tenant_access(token, normalized_tenant_id)
    plan = get_tenant_plan(normalized_tenant_id)
    limits = get_plan_limits(plan)
    return TenantPlanResponse(
        tenant_id=normalized_tenant_id,
        plan=plan,
        per_minute_limit=limits["per_minute"],
        per_day_limit=limits["per_day"],
    )


@router.put("/{tenant_id}", response_model=TenantPlanResponse)
def tenant_plan_set(
    tenant_id: str,
    body: TenantPlanUpdateRequest,
    token: dict[str, Any] = Depends(require_role("admin")),
) -> TenantPlanResponse:
    normalized_tenant_id = _normalize_tenant_id(tenant_id)
    previous_plan = get_tenant_plan(normalized_tenant_id)
    try:
        plan = set_tenant_plan(normalized_tenant_id, body.plan)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    invalidate_tenant_feature_cache(normalized_tenant_id)

    append_tenant_audit_event(
        tenant_id=normalized_tenant_id,
        actor_subject=str(token.get("sub") or ""),
        actor_role=str(token.get("role") or "user"),
        action="tenant_plan_set",
        resource="tenant.plan",
        before=previous_plan,
        after=plan,
    )

    limits = get_plan_limits(plan)
    return TenantPlanResponse(
        tenant_id=normalized_tenant_id,
        plan=plan,
        per_minute_limit=limits["per_minute"],
        per_day_limit=limits["per_day"],
    )


@router.get("/{tenant_id}/usage", response_model=TenantQuotaUsageResponse)
def tenant_plan_usage(
    tenant_id: str,
    token: dict[str, Any] = Depends(require_jwt),
) -> TenantQuotaUsageResponse:
    normalized_tenant_id = _normalize_tenant_id(tenant_id)
    ensure_tenant_access(token, normalized_tenant_id)
    usage = get_tenant_quota_usage(normalized_tenant_id)
    return TenantQuotaUsageResponse(**usage)


@router.get("/{tenant_id}/summary", response_model=TenantMonetizationSummaryResponse)
def tenant_monetization_summary(
    tenant_id: str,
    token: dict[str, Any] = Depends(require_jwt),
) -> TenantMonetizationSummaryResponse:
    normalized_tenant_id = _normalize_tenant_id(tenant_id)
    ensure_tenant_access(token, normalized_tenant_id)
    usage = get_tenant_quota_usage(normalized_tenant_id)
    features = get_tenant_features(normalized_tenant_id)

    return TenantMonetizationSummaryResponse(
        tenant_id=normalized_tenant_id,
        plan=str(usage.get("plan") or "free"),
        per_minute_limit=int(usage.get("per_minute_limit") or 0),
        per_day_limit=int(usage.get("per_day_limit") or 0),
        usage={
            modality: TenantQuotaUsageItem(**payload)
            for modality, payload in dict(usage.get("usage") or {}).items()
        },
        features={str(k): bool(v) for k, v in features.items()},
    )


@router.get("/{tenant_id}/audit", response_model=list[TenantPlanAuditEvent])
def tenant_plan_audit(
    tenant_id: str,
    _: dict[str, Any] = Depends(require_role("admin")),
) -> list[TenantPlanAuditEvent]:
    normalized_tenant_id = _normalize_tenant_id(tenant_id)
    events = get_tenant_audit_events(normalized_tenant_id, limit=100)
    return [
        TenantPlanAuditEvent(**event)
        for event in events
        if str(event.get("action", "")) == "tenant_plan_set"
    ]
