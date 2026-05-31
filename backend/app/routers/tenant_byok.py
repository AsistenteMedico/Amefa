from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict

from backend.app.services.llm_service import get_llm_settings
from backend.app.services.tenant_audit_log import append_tenant_audit_event
from backend.app.services.tenant_byok_service import (
    clear_tenant_llm_api_key,
    get_tenant_byok_metadata,
    set_tenant_llm_api_key,
    tenant_byok_enabled,
)
from backend.security.access_control import ensure_tenant_access, require_jwt, require_role

router = APIRouter(prefix="/tenant/byok", tags=["tenant-byok"])


def _normalize_tenant_id(tenant_id: str) -> str:
    normalized = tenant_id.strip().lower()
    if len(normalized) < 3 or len(normalized) > 64:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid tenant_id length",
        )
    return normalized


class TenantByokLlmUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_key: str
    provider: str | None = None


class TenantByokLlmResponse(BaseModel):
    tenant_id: str
    provider: str | None = None
    configured: bool
    api_key_hint: str | None = None
    updated_at: int | None = None
    feature_enabled: bool


@router.get("/{tenant_id}/llm", response_model=TenantByokLlmResponse)
def tenant_byok_llm_get(
    tenant_id: str,
    token: dict[str, Any] = Depends(require_jwt),
) -> TenantByokLlmResponse:
    normalized_tenant_id = _normalize_tenant_id(tenant_id)
    ensure_tenant_access(token, normalized_tenant_id)

    metadata = get_tenant_byok_metadata(normalized_tenant_id)
    feature_enabled = tenant_byok_enabled(normalized_tenant_id)
    if metadata is None:
        return TenantByokLlmResponse(
            tenant_id=normalized_tenant_id,
            provider=None,
            configured=False,
            api_key_hint=None,
            updated_at=None,
            feature_enabled=feature_enabled,
        )
    return TenantByokLlmResponse(feature_enabled=feature_enabled, **metadata)


@router.put("/{tenant_id}/llm", response_model=TenantByokLlmResponse)
def tenant_byok_llm_set(
    tenant_id: str,
    body: TenantByokLlmUpdateRequest,
    token: dict[str, Any] = Depends(require_role("admin")),
) -> TenantByokLlmResponse:
    normalized_tenant_id = _normalize_tenant_id(tenant_id)
    if not tenant_byok_enabled(normalized_tenant_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Feature 'byok' disabled for tenant",
        )

    current = get_tenant_byok_metadata(normalized_tenant_id)
    provider = body.provider or get_llm_settings().provider
    try:
        updated = set_tenant_llm_api_key(normalized_tenant_id, provider=provider, api_key=body.api_key)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

    append_tenant_audit_event(
        tenant_id=normalized_tenant_id,
        actor_subject=str(token.get("sub") or ""),
        actor_role=str(token.get("role") or "user"),
        action="tenant_byok_llm_set",
        resource="tenant.byok.llm",
        before=bool(current and current.get("configured")),
        after=True,
    )
    return TenantByokLlmResponse(feature_enabled=True, **updated)


@router.delete("/{tenant_id}/llm", response_model=TenantByokLlmResponse)
def tenant_byok_llm_delete(
    tenant_id: str,
    token: dict[str, Any] = Depends(require_role("admin")),
) -> TenantByokLlmResponse:
    normalized_tenant_id = _normalize_tenant_id(tenant_id)
    current = get_tenant_byok_metadata(normalized_tenant_id)
    clear_tenant_llm_api_key(normalized_tenant_id)
    append_tenant_audit_event(
        tenant_id=normalized_tenant_id,
        actor_subject=str(token.get("sub") or ""),
        actor_role=str(token.get("role") or "user"),
        action="tenant_byok_llm_delete",
        resource="tenant.byok.llm",
        before=bool(current and current.get("configured")),
        after=False,
    )
    return TenantByokLlmResponse(
        tenant_id=normalized_tenant_id,
        provider=current.get("provider") if current else None,
        configured=False,
        api_key_hint=None,
        updated_at=None,
        feature_enabled=tenant_byok_enabled(normalized_tenant_id),
    )