from datetime import datetime, timedelta, timezone
from uuid import uuid4
from uuid import UUID

import jwt
from argon2 import PasswordHasher

from app.core.config import settings

_password_hash = PasswordHasher()
ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _password_hash.verify(password_hash, password)
    except Exception:
        return False


def create_access_token(user_id: UUID, session_id: str | None = None) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
        "type": "access",
        "jti": session_id or str(uuid4()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=ALGORITHM)


def decode_access_claims(token: str) -> dict:
    payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[ALGORITHM])
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Invalid token type")
    return payload

def decode_access_token(token: str) -> UUID:
    """Backward-compatible subject decoder for existing integrations."""
    return UUID(decode_access_claims(token)["sub"])
