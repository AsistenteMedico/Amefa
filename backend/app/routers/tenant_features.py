from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict

from backend.app.services.tenant_audit_log import append_tenant_audit_event, get_tenant_audit_events
from backend.app.services.tenant_feature_flags import get_tenant_features, set_tenant_feature
from backend.security.access_control import ensure_tenant_access, require_jwt, require_role

router = APIRouter(prefix="/tenant/features", tags=["tenant-features"])


def _normalize_tenant_id(tenant_id: str) -> str:
    normalized = tenant_id.strip().lower()
    if len(normalized) < 3 or len(normalized) > 64:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid tenant_id length",
        )
    return normalized


class TenantFeatureUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool


class TenantFeatureResponse(BaseModel):
    tenant_id: str
    features: dict[str, bool]


class TenantAuditEvent(BaseModel):
    timestamp: int
    tenant_id: str
    actor_subject: str
    actor_role: str
    action: str
    resource: str
    before: bool | None = None
    after: bool | None = None


@router.get("/{tenant_id}", response_model=TenantFeatureResponse)
def tenant_features_get(
    tenant_id: str,
    token: dict[str, Any] = Depends(require_jwt),
) -> TenantFeatureResponse:
    normalized_tenant_id = _normalize_tenant_id(tenant_id)
    ensure_tenant_access(token, normalized_tenant_id)
    return TenantFeatureResponse(tenant_id=normalized_tenant_id, features=get_tenant_features(normalized_tenant_id))


@router.put("/{tenant_id}/{feature_name}", response_model=TenantFeatureResponse)
def tenant_feature_set(
    tenant_id: str,
    feature_name: str,
    body: TenantFeatureUpdateRequest,
    token: dict[str, Any] = Depends(require_role("admin")),
) -> TenantFeatureResponse:
    normalized_tenant_id = _normalize_tenant_id(tenant_id)
    previous = get_tenant_features(normalized_tenant_id)
    previous_enabled = previous.get(feature_name.strip().lower())

    try:
        updated = set_tenant_feature(normalized_tenant_id, feature_name, body.enabled)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    append_tenant_audit_event(
        tenant_id=normalized_tenant_id,
        actor_subject=str(token.get("sub") or ""),
        actor_role=str(token.get("role") or "user"),
        action="tenant_feature_set",
        resource=f"tenant.features.{feature_name.strip().lower()}",
        before=previous_enabled,
        after=updated.get(feature_name.strip().lower()),
    )

    return TenantFeatureResponse(tenant_id=normalized_tenant_id, features=updated)


@router.get("/{tenant_id}/audit", response_model=list[TenantAuditEvent])
def tenant_features_audit(
    tenant_id: str,
    _: dict[str, Any] = Depends(require_role("admin")),
) -> list[TenantAuditEvent]:
    normalized_tenant_id = _normalize_tenant_id(tenant_id)
    events = get_tenant_audit_events(normalized_tenant_id, limit=100)
    return [
        TenantAuditEvent(**event)
        for event in events
        if str(event.get("action", "")) == "tenant_feature_set"
    ]
