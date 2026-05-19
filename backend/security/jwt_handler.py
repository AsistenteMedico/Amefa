import os
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from jose import JWTError, jwt

ALGORITHM = "HS256"
_ALLOWED_ROLES = frozenset({"user", "admin"})


def _current_secret() -> str:
    secret = os.getenv("JWT_SECRET", "CHANGE_ME_SECRET")
    if secret == "CHANGE_ME_SECRET":
        raise RuntimeError("JWT_SECRET must be set for production")
    return secret


def _previous_secret() -> str | None:
    value = os.getenv("JWT_PREVIOUS_SECRET", "").strip()
    return value if value else None


def token_ttl_seconds() -> int:
    return int(os.getenv("JWT_EXPIRES_SECONDS", "900"))


def _normalize_role(role: str | None) -> str:
    normalized = (role or "user").strip().lower()
    if normalized not in _ALLOWED_ROLES:
        raise ValueError(f"Invalid JWT role: {role}")
    return normalized


def _admin_subjects() -> set[str]:
    raw = os.getenv("JWT_ADMIN_SUBJECTS", "")
    return {item.strip() for item in raw.split(",") if item.strip()}


def _normalize_subject(subject: str) -> str:
    normalized = subject.strip()
    if not normalized:
        raise ValueError("Invalid JWT subject")
    return normalized


def _normalize_device_id(device_id: str | None) -> str | None:
    normalized = (device_id or "").strip()
    return normalized if normalized else None


def role_for_subject(subject: str) -> str:
    return "admin" if subject.strip() in _admin_subjects() else "user"


def create_access_token(subject: str, *, role: str | None = None) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(seconds=token_ttl_seconds())
    normalized_subject = _normalize_subject(subject)
    normalized_role = _normalize_role(role or role_for_subject(subject))
    payload = {
        "sub": normalized_subject,
        "role": normalized_role,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "jti": str(uuid.uuid4()),
    }
    if normalized_role == "user":
        payload["device_id"] = normalized_subject
    return jwt.encode(payload, _current_secret(), algorithm=ALGORITHM)


def decode_token(token: str) -> dict:
    candidate_secrets = [_current_secret()]
    previous = _previous_secret()
    if previous:
        candidate_secrets.append(previous)

    for secret in candidate_secrets:
        try:
            payload = jwt.decode(token, secret, algorithms=[ALGORITHM])
            payload["role"] = _normalize_role(payload.get("role", "user"))
            payload["sub"] = _normalize_subject(str(payload.get("sub", "")))
            payload["device_id"] = _normalize_device_id(payload.get("device_id"))
            if payload["role"] == "user" and payload["device_id"] is None:
                payload["device_id"] = payload["sub"]
            return payload
        except (JWTError, ValueError):
            continue

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
    )
