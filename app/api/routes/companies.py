import uuid
from pydantic import BaseModel, Field, ConfigDict
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, get_db
from app.models.identity import Company, CompanyMember, Role, User
from app.core.permissions import ROLE_PERMISSIONS
from app.schemas.identity import (
    CompanyCreate,
    CompanyRead,
    MembershipCreate,
    MembershipRead,
)

router = APIRouter(prefix="/api/v1", tags=["Companies and memberships"])
ALLOWED_ROLES = {"owner", "admin", "accountant", "viewer"}


def _membership_or_404(
    db: Session, company_id: uuid.UUID, user_id: uuid.UUID
) -> CompanyMember:
    membership = db.scalar(
        select(CompanyMember)
        .options(joinedload(CompanyMember.role))
        .where(
            CompanyMember.company_id == company_id,
            CompanyMember.user_id == user_id,
            CompanyMember.status == "active",
        )
    )
    if membership is None:
        raise HTTPException(status_code=404, detail="عضویت فعال در این شرکت پیدا نشد.")
    return membership


def _membership_read(membership: CompanyMember) -> MembershipRead:
    return MembershipRead(
        id=membership.id,
        company_id=membership.company_id,
        user=membership.user,
        role=membership.role.name if membership.role else None,
        status=membership.status,
        created_at=None,
    )


@router.post(
    "/companies", response_model=CompanyRead, status_code=status.HTTP_201_CREATED
)
def create_company(
    payload: CompanyCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    company = Company(
        name=payload.name,
        legal_name=payload.legal_name,
        national_id=payload.national_id,
        economic_code=payload.economic_code,
        currency_code=payload.currency_code,
    )
    owner_role = Role(company=company, name="owner")
    membership = CompanyMember(
        company=company, user=current_user, role=owner_role, status="active"
    )
    db.add_all([company, owner_role, membership])
    try:
        db.commit()
        db.refresh(company)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="اطلاعات شرکت با محدودیت‌های دیتابیس سازگار نیست."
        )
    return company


@router.get("/companies", response_model=list[CompanyRead])
def list_my_companies(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return list(
        db.scalars(
            select(Company)
            .join(CompanyMember, CompanyMember.company_id == Company.id)
            .where(
                CompanyMember.user_id == current_user.id,
                CompanyMember.status == "active",
                Company.is_active.is_(True),
            )
            .order_by(Company.name)
        ).all()
    )


@router.post(
    "/companies/{company_id}/members",
    response_model=MembershipRead,
    status_code=status.HTTP_201_CREATED,
)
def add_company_member(
    company_id: uuid.UUID,
    payload: MembershipCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    company = db.get(Company, company_id)
    if company is None or not company.is_active:
        raise HTTPException(status_code=404, detail="شرکت پیدا نشد.")

    actor_membership = _membership_or_404(db, company_id, current_user.id)
    actor_role = actor_membership.role.name if actor_membership.role else None
    if actor_role not in {"owner", "admin"}:
        raise HTTPException(
            status_code=403, detail="اجازه افزودن عضو به این شرکت را ندارید."
        )

    requested_role = payload.role
    if requested_role not in ALLOWED_ROLES or requested_role == "owner":
        raise HTTPException(status_code=422, detail="نقش انتخاب‌شده معتبر نیست.")
    if actor_role == "admin" and requested_role == "admin":
        raise HTTPException(
            status_code=403, detail="مدیر نمی‌تواند مدیر دیگری اضافه کند."
        )

    target_user = db.scalar(
        select(User).where(User.email == payload.email, User.is_active.is_(True))
    )
    if target_user is None:
        raise HTTPException(
            status_code=404,
            detail="کاربری با این ایمیل پیدا نشد. ابتدا کاربر باید ثبت‌نام کند.",
        )

    existing = db.scalar(
        select(CompanyMember).where(
            CompanyMember.company_id == company_id,
            CompanyMember.user_id == target_user.id,
        )
    )
    if existing:
        raise HTTPException(status_code=409, detail="این کاربر از قبل عضو شرکت است.")

    role = db.scalar(
        select(Role).where(Role.company_id == company_id, Role.name == requested_role)
    )
    if role is None:
        role = Role(company_id=company_id, name=requested_role)
        db.add(role)
        db.flush()

    membership = CompanyMember(
        company_id=company_id, user_id=target_user.id, role_id=role.id, status="active"
    )
    db.add(membership)
    try:
        db.commit()
        db.refresh(membership)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="عضویت هم‌زمان ایجاد شده یا با محدودیت دیتابیس تعارض دارد.",
        )
    membership = db.scalar(
        select(CompanyMember)
        .options(joinedload(CompanyMember.user), joinedload(CompanyMember.role))
        .where(CompanyMember.id == membership.id)
    )
    return _membership_read(membership)


@router.get("/companies/{company_id}/members", response_model=list[MembershipRead])
def list_company_members(
    company_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _membership_or_404(db, company_id, current_user.id)
    members = (
        db.scalars(
            select(CompanyMember)
            .options(joinedload(CompanyMember.user), joinedload(CompanyMember.role))
            .where(
                CompanyMember.company_id == company_id, CompanyMember.status == "active"
            )
            .order_by(CompanyMember.id)
        )
        .unique()
        .all()
    )
    return [_membership_read(member) for member in members]


@router.get("/companies/{company_id}/permissions")
def get_my_permissions(
    company_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    membership = _membership_or_404(db, company_id, current_user.id)
    role_name = membership.role.name if membership.role else None
    permissions = sorted(ROLE_PERMISSIONS.get(role_name or "", set()))
    return {
        "role": role_name,
        "permissions": permissions,
        "is_owner": role_name == "owner",
    }


@router.patch("/companies/{company_id}/members/{member_id}")
def update_company_member(
    company_id: uuid.UUID,
    member_id: uuid.UUID,
    payload: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    actor = _membership_or_404(db, company_id, current_user.id)
    actor_role = actor.role.name if actor.role else None
    if actor_role not in {"owner", "admin"}:
        raise HTTPException(403, "اجازه مدیریت اعضا را ندارید.")
    target = db.scalar(
        select(CompanyMember)
        .options(joinedload(CompanyMember.role))
        .where(CompanyMember.id == member_id, CompanyMember.company_id == company_id)
    )
    if target is None:
        raise HTTPException(404, "عضو موردنظر پیدا نشد.")
    target_role = target.role.name if target.role else None
    if target_role == "owner":
        raise HTTPException(403, "نقش مالک از این مسیر قابل تغییر یا تعلیق نیست.")
    new_role = payload.get("role")
    new_status = payload.get("status")
    if new_role is not None:
        if new_role not in {"admin", "accountant", "viewer"}:
            raise HTTPException(422, "نقش معتبر نیست.")
        if actor_role == "admin" and new_role == "admin":
            raise HTTPException(403, "مدیر نمی‌تواند مدیر دیگری تعیین کند.")
        role = db.scalar(
            select(Role).where(Role.company_id == company_id, Role.name == new_role)
        )
        if role is None:
            role = Role(company_id=company_id, name=new_role)
            db.add(role)
            db.flush()
        target.role = role
    if new_status is not None:
        if new_status not in {"active", "suspended"}:
            raise HTTPException(422, "وضعیت عضویت معتبر نیست.")
        target.status = new_status
    db.commit()
    return {
        "id": str(target.id),
        "role": target.role.name if target.role else None,
        "status": target.status,
    }


class CompanyUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    name: str = Field(min_length=1, max_length=200)
    legal_name: str | None = Field(default=None, max_length=250)
    national_id: str | None = Field(default=None, max_length=20)
    economic_code: str | None = Field(default=None, max_length=30)


@router.get("/companies/{company_id}", response_model=CompanyRead)
def company_detail(
    company_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from app.api.routes.chart import chart_role

    chart_role(db, company_id, current_user.id)
    return db.get(Company, company_id)


@router.patch("/companies/{company_id}", response_model=CompanyRead)
def update_company(
    company_id: uuid.UUID,
    payload: CompanyUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from app.api.routes.chart import chart_role

    chart_role(db, company_id, current_user.id, write=True)
    company = db.get(Company, company_id)
    for key, value in payload.model_dump().items():
        setattr(company, key, value)
    db.commit()
    db.refresh(company)
    return company
