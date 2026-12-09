"""One-use password links and database-backed request limits."""

import logging
import smtplib
import ssl
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from hashlib import sha256
from hmac import digest as hmac_digest
from secrets import token_urlsafe
from urllib.parse import urlencode

from sqlalchemy import case, delete, select, update
from sqlalchemy.dialects.postgresql import insert

from app.core.config import settings
from app.core.security import hash_password, verify_password
from app.db.session import SessionLocal
from app.models.identity import AuthRequestLimit, AuthSession, PasswordReset, User

logger = logging.getLogger(__name__)


def allow_request(db, purpose, identity, maximum, window_minutes=15):
    now = datetime.now(UTC)
    expires = now + timedelta(minutes=window_minutes)
    key = hmac_digest(
        settings.jwt_secret_key.encode(), f"{purpose}:{identity}".encode(), "sha256"
    ).hex()
    table = AuthRequestLimit
    statement = insert(table).values(key=key, expires_at=expires, attempts=1)
    expired = table.expires_at <= now
    statement = statement.on_conflict_do_update(
        index_elements=[table.key],
        set_={
            "expires_at": case((expired, expires), else_=table.expires_at),
            "attempts": case((expired, 1), else_=table.attempts + 1),
        },
        where=expired | (table.attempts < maximum),
    ).returning(table.attempts)
    allowed = db.scalar(statement) is not None
    db.commit()
    return allowed


def send_mail(recipient, subject, body):
    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    context = ssl.create_default_context()
    if settings.smtp_implicit_tls:
        connection = smtplib.SMTP_SSL(
            settings.smtp_host, settings.smtp_port, timeout=8, context=context
        )
    else:
        connection = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=8)
    with connection as smtp:
        if not settings.smtp_implicit_tls:
            smtp.starttls(context=context)
        if settings.smtp_username:
            smtp.login(
                settings.smtp_username, settings.smtp_password.get_secret_value()
            )
        smtp.send_message(message)


def token_digest(token):
    return sha256(token.encode()).hexdigest()


def issue_reset(db, email):
    user = db.scalar(
        select(User)
        .where(User.email == email, User.is_active.is_(True))
        .with_for_update()
    )
    if user is None:
        return None
    token = token_urlsafe(32)
    db.execute(delete(PasswordReset).where(PasswordReset.user_id == user.id))
    db.add(
        PasswordReset(
            digest=token_digest(token),
            user_id=user.id,
            expires_at=datetime.now(UTC) + timedelta(minutes=30),
        )
    )
    db.commit()
    return token


def deliver_reset(email):
    try:
        with SessionLocal() as db:
            token = issue_reset(db, email)
        if token:
            link = (
                f"{settings.public_origin}/reset-password?{urlencode({'token': token})}"
            )
            send_mail(
                email,
                "بازیابی رمز حساب‌یار",
                f"برای تعیین رمز جدید تا ۳۰ دقیقه این نشانی را باز کنید:\n{link}\nاگر درخواست نداده‌اید این پیام را نادیده بگیرید.",
            )
    except (OSError, smtplib.SMTPException, ValueError):
        logger.warning("password_reset_delivery_failed")


def update_password(db, user, password, now):
    user.password_hash = hash_password(password)
    db.execute(delete(PasswordReset).where(PasswordReset.user_id == user.id))
    db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    db.commit()


def reset_password(db, token, password):
    if not (32 <= len(token) <= 128 and 12 <= len(password) <= 128):
        return False
    digest = token_digest(token)
    user_id = db.scalar(
        select(PasswordReset.user_id).where(PasswordReset.digest == digest)
    )
    if user_id is None:
        return False
    user = db.scalar(
        select(User)
        .where(User.id == user_id, User.is_active.is_(True))
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    now = datetime.now(UTC)
    if user is None or not db.scalar(
        select(PasswordReset.digest).where(
            PasswordReset.digest == digest, PasswordReset.expires_at > now
        )
    ):
        return False
    update_password(db, user, password, now)
    return True


def change_password(db, user_id, old, new):
    user = db.scalar(
        select(User)
        .where(User.id == user_id, User.is_active.is_(True))
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if (
        user is None
        or len(old) > 128
        or not 12 <= len(new) <= 128
        or not verify_password(old, user.password_hash)
    ):
        return False
    update_password(db, user, new, datetime.now(UTC))
    return True
