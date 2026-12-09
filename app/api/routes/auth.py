from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.api.deps import get_current_user, get_db
from app.core.security import (
    create_access_token,
    hash_password,
    verify_password,
    decode_access_claims,
)
from app.core.config import settings
from app.services import account_recovery
from app.models.identity import User, AuthSession, Company, CompanyMember, Role
from app.schemas.identity import (
    LoginRequest,
    UserRead,
    UserRegister,
    CompanyCreate,
    CompanyRead,
    RegisterResponse,
    TokenRead,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


def _issue_session(user: User, db: Session, response: Response | None):
    now = datetime.now(timezone.utc)
    jti = str(uuid4())
    expires = now + timedelta(minutes=settings.access_token_expire_minutes)
    session = AuthSession(user_id=user.id, token_jti=jti, expires_at=expires)
    db.add(session)
    db.commit()
    token = create_access_token(user.id, jti)
    if response is not None:
        response.set_cookie(
            settings.auth_cookie_name,
            token,
            httponly=True,
            secure=(
                settings.auth_cookie_secure
                or settings.environment.lower() == "production"
            ),
            samesite=settings.auth_cookie_samesite,
            max_age=settings.access_token_expire_minutes * 60,
            path="/",
        )
    return token


def create_registered_user(
    payload: UserRegister, db: Session, response: Response | None = None
):
    if db.scalar(select(User.id).where(User.email == payload.email)):
        raise HTTPException(409, "این ایمیل قبلاً ثبت شده است.")
    user = User(
        email=payload.email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    try:
        db.flush()
        token = _issue_session(user, db, response)
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "این ایمیل قبلاً ثبت شده است.")
    return user, TokenRead(
        access_token=token, expires_in=settings.access_token_expire_minutes * 60
    )


def authenticate_user(
    payload: LoginRequest, db: Session, response: Response | None = None, *, request: Request | None = None
):
    email = payload.email.strip().lower()
    if request is not None:
        peer = request.client.host if request.client else "unknown"
        if not account_recovery.allow_request(db, "login-ip", peer, 80) or not account_recovery.allow_request(db, "login-account", email[:320], 12):
            raise HTTPException(429, "تلاش برای ورود زیاد بوده است. ۱۵ دقیقه دیگر دوباره امتحان کنید.")
    if len(email) > 320 or len(payload.password) > 128:
        raise HTTPException(401, "ایمیل یا رمز عبور نادرست است.")
    user = db.scalar(select(User).where(User.email == email).with_for_update())
    if (
        user is None
        or not user.is_active
        or not verify_password(payload.password, user.password_hash)
    ):
        raise HTTPException(401, "ایمیل یا رمز عبور نادرست است.")
    token = _issue_session(user, db, response)
    return user, TokenRead(
        access_token=token, expires_in=settings.access_token_expire_minutes * 60
    )


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: UserRegister, response: Response, db: Session = Depends(get_db)):
    user, _token = create_registered_user(payload, db, response)
    return {"user": UserRead.model_validate(user), "next": "company-selection"}


@router.post("/login")
def login(payload: LoginRequest, response: Response, request: Request, db: Session = Depends(get_db)):
    user, _token = authenticate_user(payload, db, response, request=request)
    return {"user": UserRead.model_validate(user), "next": "company-selection"}


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    token = request.cookies.get(settings.auth_cookie_name)
    if token:
        try:
            claims = decode_access_claims(token)
            row = db.scalar(
                select(AuthSession).where(AuthSession.token_jti == claims.get("jti"))
            )
            if row and row.revoked_at is None:
                row.revoked_at = datetime.now(timezone.utc)
                db.commit()
        except Exception:
            db.rollback()
    response.delete_cookie(
        settings.auth_cookie_name,
        path="/",
        httponly=True,
        secure=(
            settings.auth_cookie_secure or settings.environment.lower() == "production"
        ),
        samesite=settings.auth_cookie_samesite,
    )
    response.delete_cookie(
        "hesabyar_active_company",
        path="/",
        httponly=True,
        secure=(
            settings.auth_cookie_secure or settings.environment.lower() == "production"
        ),
        samesite=settings.auth_cookie_samesite,
    )


@router.get("/me")
def me(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    token = request.cookies.get(settings.auth_cookie_name)
    active_company_id = None
    if token:
        try:
            claims = decode_access_claims(token)
            session = db.scalar(
                select(AuthSession).where(
                    AuthSession.token_jti == claims.get("jti"),
                    AuthSession.revoked_at.is_(None),
                )
            )
            active_company_id = (
                str(session.active_company_id)
                if session and session.active_company_id
                else None
            )
        except Exception:
            pass
    return {
        "user": UserRead.model_validate(current_user),
        "active_company_id": active_company_id,
    }


@router.get("/sessions")
def sessions(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    token = request.cookies.get(settings.auth_cookie_name)
    current_jti = decode_access_claims(token).get("jti") if token else None
    rows = db.scalars(
        select(AuthSession)
        .where(
            AuthSession.user_id == current_user.id,
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > datetime.now(timezone.utc),
        )
        .order_by(AuthSession.created_at.desc())
    ).all()
    return [
        {
            "id": str(x.id),
            "created_at": x.created_at,
            "expires_at": x.expires_at,
            "is_current": x.token_jti == current_jti,
        }
        for x in rows
    ]


@router.post("/sessions/revoke-others", status_code=204)
def revoke_other_sessions(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    token = request.cookies.get(settings.auth_cookie_name)
    current_jti = decode_access_claims(token).get("jti") if token else None
    rows = db.scalars(
        select(AuthSession).where(
            AuthSession.user_id == current_user.id,
            AuthSession.revoked_at.is_(None),
            AuthSession.token_jti != current_jti,
        )
    ).all()
    for row in rows:
        row.revoked_at = datetime.now(timezone.utc)
    db.commit()


@router.get("/companies")
def my_companies(
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    rows = db.execute(
        select(Company, Role.name)
        .join(CompanyMember, CompanyMember.company_id == Company.id)
        .outerjoin(
            Role, (Role.id == CompanyMember.role_id) & (Role.company_id == Company.id)
        )
        .where(
            CompanyMember.user_id == current_user.id,
            CompanyMember.status == "active",
            Company.is_active.is_(True),
        )
        .order_by(Company.name)
    ).all()
    return [
        {"company": CompanyRead.model_validate(c), "role": role} for c, role in rows
    ]


@router.post("/companies", status_code=201)
def create_company(
    payload: CompanyCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    company = Company(
        name=payload.name,
        legal_name=payload.legal_name,
        national_id=payload.national_id,
        economic_code=payload.economic_code,
        currency_code=payload.currency_code,
    )
    role = Role(company=company, name="owner")
    membership = CompanyMember(
        company=company, user=current_user, role=role, status="active"
    )
    db.add_all([company, role, membership])
    db.commit()
    db.refresh(company)
    return {"company": CompanyRead.model_validate(company), "role": "owner"}


def bind_active_company(company_id, user, token, db):
    """Bind a validated workspace to an explicit session, including a newly issued one."""
    company_id = UUID(str(company_id))
    if not token:
        raise HTTPException(401, "نشست معتبر نیست.")
    try:
        jti = decode_access_claims(token).get("jti")
    except Exception as error:
        raise HTTPException(401, "نشست معتبر نیست.") from error
    member = db.scalar(
        select(CompanyMember)
        .join(Company, Company.id == CompanyMember.company_id)
        .where(
            CompanyMember.company_id == company_id,
            CompanyMember.user_id == user.id,
            CompanyMember.status == "active",
            Company.is_active.is_(True),
        )
    )
    if member is None:
        raise HTTPException(403, "به این شرکت دسترسی ندارید.")
    session = db.scalar(
        select(AuthSession).where(
            AuthSession.token_jti == jti,
            AuthSession.user_id == user.id,
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > datetime.now(timezone.utc),
        )
    )
    if session is None:
        raise HTTPException(401, "نشست معتبر نیست.")
    session.active_company_id = company_id
    db.commit()
    return company_id


@router.post("/companies/{company_id}/select")
def select_company(
    company_id: UUID,
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    selected = bind_active_company(
        company_id, current_user, request.cookies.get(settings.auth_cookie_name), db
    )
    response.set_cookie(
        "hesabyar_active_company",
        str(selected),
        httponly=True,
        secure=(
            settings.auth_cookie_secure or settings.environment.lower() == "production"
        ),
        samesite=settings.auth_cookie_samesite,
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )
    return {"active_company_id": str(selected), "status": "selected"}
