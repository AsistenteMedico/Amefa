from typing import Any

from fastapi import Depends, Header, HTTPException, status

from backend.security.jwt_handler import decode_token


def require_jwt(authorization: str = Header(default="")) -> dict[str, Any]:
    if not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token",
        )
    return decode_token(authorization.split(" ", maxsplit=1)[1])


def require_role(*allowed_roles: str):
    normalized_allowed = frozenset(role.strip().lower() for role in allowed_roles if role.strip())

    def _require(token: dict[str, Any] = Depends(require_jwt)) -> dict[str, Any]:
        role = str(token.get("role", "user")).strip().lower()
        if role not in normalized_allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )
        return token

    return _require


def ensure_device_access(token: dict[str, Any], device_id: str) -> None:
    if str(token.get("role", "user")).strip().lower() == "admin":
        return

    normalized_device_id = device_id.strip()
    normalized_token_device_id = str(token.get("device_id") or "").strip()
    if normalized_token_device_id != normalized_device_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Device access forbidden",
        )


def ensure_tenant_access(token: dict[str, Any], tenant_id: str) -> None:
    if str(token.get("role", "user")).strip().lower() == "admin":
        return

    normalized_tenant_id = tenant_id.strip().lower()
    normalized_token_tenant_id = str(token.get("tenant_id") or "").strip().lower()
    if normalized_tenant_id != normalized_token_tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant access forbidden",
        )