from collections.abc import Generator
from datetime import datetime, timezone
from uuid import UUID
from app.core.config import settings
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decode_access_claims
from app.db.session import SessionLocal
from app.models.identity import User, AuthSession

bearer_scheme = HTTPBearer(auto_error=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="اعتبارسنجی هویت ناموفق است.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    token = credentials.credentials if credentials else request.cookies.get(settings.auth_cookie_name)
    if not token:
        raise unauthorized
    try:
        claims = decode_access_claims(token)
        user_id = UUID(claims["sub"])
        jti = claims.get("jti")
        if not jti:
            raise unauthorized
        if jti:
            session = db.scalar(select(AuthSession).where(AuthSession.token_jti == jti, AuthSession.revoked_at.is_(None)))
            if session is None or session.expires_at <= datetime.now(timezone.utc) or session.user_id != user_id:
                raise unauthorized
    except (InvalidTokenError, ValueError, KeyError):
        raise unauthorized
    user = db.scalar(select(User).where(User.id == user_id, User.is_active.is_(True)))
    if user is None:
        raise unauthorized
    db.info["audit_actor"] = user.id
    return user
