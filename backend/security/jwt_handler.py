import os
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from jose import JWTError, jwt

ALGORITHM = "HS256"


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


def create_access_token(subject: str) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(seconds=token_ttl_seconds())
    payload = {
        "sub": subject,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "jti": str(uuid.uuid4()),
    }
    return jwt.encode(payload, _current_secret(), algorithm=ALGORITHM)


def decode_token(token: str) -> dict:
    candidate_secrets = [_current_secret()]
    previous = _previous_secret()
    if previous:
        candidate_secrets.append(previous)

    for secret in candidate_secrets:
        try:
            return jwt.decode(token, secret, algorithms=[ALGORITHM])
        except JWTError:
            continue

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
    )
