from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models.accounting import Account, AccountDefault
from app.models.identity import Company, CompanyMember, Role, User
from app.schemas.chart import (
    AccountCreate,
    AccountRead,
    AccountUpdate,
    ChartRead,
    DefaultAccountUpdate,
)
from app.services.chart_template import DEFAULT_ACCOUNTS, NORMAL_BALANCES, ROOTS

router = APIRouter(prefix="/api/v1/companies/{company_id}", tags=["Chart of accounts"])
MANAGERS = {"owner", "admin"}
Db = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


def chart_role(db: Session, company_id: UUID, user_id: UUID, *, write: bool = False) -> str | None:
    query = (
        select(Role.name)
        .select_from(Company)
        .join(CompanyMember, CompanyMember.company_id == Company.id)
        .outerjoin(Role, (Role.id == CompanyMember.role_id) & (Role.company_id == Company.id))
        .where(
            Company.id == company_id,
            Company.is_active.is_(True),
            CompanyMember.user_id == user_id,
            CompanyMember.status == "active",
        )
    )
    if write:
        # Serialize changes to each company's hierarchy and default assignments.
        query = query.with_for_update(of=Company)
    row = db.execute(query).one_or_none()
    if row is None:
        raise HTTPException(404, "شرکت یا عضویت فعال پیدا نشد.")
    role = row.name
    if role not in MANAGERS | {"accountant", "viewer"}:
        raise HTTPException(403, "برای این عضویت نقش مالی تعریف نشده است.")
    if write and role not in MANAGERS:
        raise HTTPException(403, "تغییر کدینگ فقط برای مالک یا مدیر شرکت مجاز است.")
    db.info["audit_actor"] = user_id
    return role


def account_or_404(db: Session, company_id: UUID, account_id: UUID) -> Account:
    account = db.scalar(select(Account).where(Account.company_id == company_id, Account.id == account_id))
    if account is None:
        raise HTTPException(404, "حساب در این شرکت پیدا نشد.")
    return account


def commit_chart(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(409, "کد حساب تکراری است یا تغییر با ساختار کدینگ تعارض دارد.") from error


def chart_data(db: Session, company_id: UUID, role: str | None) -> ChartRead:
    # One snapshot also keeps the displayed assignments consistent with account states.
    rows = db.execute(
        select(Account, AccountDefault.purpose)
        .outerjoin(AccountDefault, (AccountDefault.company_id == Account.company_id)
                   & (AccountDefault.account_id == Account.id))
        .where(Account.company_id == company_id)
        .order_by(Account.code)
    ).all()
    accounts = {account.id: account for account, _ in rows}
    assignments = {purpose: account.id for account, purpose in rows if purpose is not None}
    defaults = []
    for purpose, (label, subsidiary, _) in DEFAULT_ACCOUNTS.items():
        account_type = ROOTS[subsidiary[:2]][1]
        defaults.append({
            "purpose": purpose,
            "label": label,
            "account_type": account_type,
            "normal_balance": NORMAL_BALANCES[account_type],
            "account_id": assignments.get(purpose),
        })
    return ChartRead(role=role, can_manage=role in MANAGERS, accounts=list(accounts.values()), defaults=defaults)


@router.get("/chart-of-accounts", response_model=ChartRead)
def get_chart(company_id: UUID, db: Db, user: CurrentUser):
    return chart_data(db, company_id, chart_role(db, company_id, user.id))


@router.post("/accounts", response_model=AccountRead, status_code=201)
def create_account(company_id: UUID, payload: AccountCreate, db: Db, user: CurrentUser):
    chart_role(db, company_id, user.id, write=True)
    account = build_account(company_id, payload, db)
    commit_chart(db)
    return account


def build_account(company_id: UUID, payload: AccountCreate, db: Session) -> Account:
    if payload.parent_id is None:
        if payload.account_type is None or payload.is_group is False:
            raise HTTPException(422, "حساب کل باید نوع حساب داشته باشد و گروهی باشد.")
        level, account_type, is_group = 1, payload.account_type, True
    else:
        parent = account_or_404(db, company_id, payload.parent_id)
        if not parent.is_active or not parent.is_group or parent.level not in (1, 2):
            raise HTTPException(422, "والد باید حساب کل یا معینِ فعال و گروهی باشد.")
        level, account_type = parent.level + 1, parent.account_type
        if payload.account_type is not None and payload.account_type != account_type:
            raise HTTPException(422, "نوع حساب باید با نوع والد یکسان باشد.")
        if level == 3 and payload.is_group:
            raise HTTPException(422, "حساب تفصیلی باید قابل ثبت باشد و زیرحساب ندارد.")
        is_group = bool(payload.is_group)
    account = Account(
        company_id=company_id,
        parent_id=payload.parent_id,
        code=payload.code,
        name=payload.name,
        account_type=account_type,
        normal_balance=payload.normal_balance or NORMAL_BALANCES[account_type],
        level=level,
        is_group=is_group,
        is_cash_equivalent=parent.is_cash_equivalent if payload.parent_id else False,
    )
    db.add(account)
    return account


@router.patch("/accounts/{account_id}", response_model=AccountRead)
def update_account(company_id: UUID, account_id: UUID, payload: AccountUpdate, db: Db, user: CurrentUser):
    chart_role(db, company_id, user.id, write=True)
    account = account_or_404(db, company_id, account_id)
    if payload.is_active and account.parent_id:
        parent = account_or_404(db, company_id, account.parent_id)
        if not parent.is_active:
            raise HTTPException(409, "ابتدا حساب والد را فعال کنید.")
    if payload.is_active is False:
        active_child = db.scalar(
            select(Account.id)
            .where(Account.company_id == company_id, Account.parent_id == account.id, Account.is_active.is_(True))
            .limit(1)
        )
        assignment = db.scalar(
            select(AccountDefault.purpose)
            .where(AccountDefault.company_id == company_id, AccountDefault.account_id == account.id)
            .limit(1)
        )
        if active_child or assignment:
            raise HTTPException(409, "ابتدا زیرحساب‌های فعال یا انتساب پیش‌فرض این حساب را تغییر دهید.")
    if payload.name is not None:
        account.name = payload.name
    if payload.is_active is not None:
        account.is_active = payload.is_active
    commit_chart(db)
    return account


@router.put("/account-defaults/{purpose}", response_model=ChartRead)
def assign_default(company_id: UUID, purpose: str, payload: DefaultAccountUpdate, db: Db, user: CurrentUser):
    role = chart_role(db, company_id, user.id, write=True)
    definition = DEFAULT_ACCOUNTS.get(purpose)
    if definition is None:
        raise HTTPException(404, "کاربرد پیش‌فرض پیدا نشد.")
    account = account_or_404(db, company_id, payload.account_id)
    expected_type = ROOTS[definition[1][:2]][1]
    if (not account.is_active or account.is_group or account.account_type != expected_type
            or account.normal_balance != NORMAL_BALANCES[expected_type]):
        raise HTTPException(422, "حساب پیش‌فرض باید فعال، قابل ثبت و دارای نوع و ماهیت مناسب باشد.")
    if purpose in {'bank', 'cash'}:
        account.is_cash_equivalent = True
    assignment = db.get(AccountDefault, (company_id, purpose))
    if assignment is None:
        db.add(AccountDefault(company_id=company_id, purpose=purpose, account_id=account.id))
    else:
        assignment.account_id = account.id
    commit_chart(db)
    return chart_data(db, company_id, role)


@router.post("/chart-of-accounts/seed", response_model=ChartRead)
def seed_chart(company_id: UUID, db: Db, user: CurrentUser):
    role = chart_role(db, company_id, user.id, write=True)
    accounts = {
        row.code: row
        for row in db.scalars(select(Account).where(Account.company_id == company_id))
    }
    assigned = set(db.scalars(select(AccountDefault.purpose).where(AccountDefault.company_id == company_id)))

    def ensure_account(code, name, account_type, parent, is_group):
        parent_id = parent.id if parent else None
        level = parent.level + 1 if parent else 1
        balance = NORMAL_BALANCES[account_type]
        account = accounts.get(code)
        if account is not None:
            structure = (account.parent_id, account.level, account.account_type, account.normal_balance, account.is_group)
            if structure != (parent_id, level, account_type, balance, is_group) or not account.is_active:
                raise HTTPException(409, f"حساب موجود با کد {code} با الگوی پایه سازگار نیست.")
            return account

        account = Account(
            id=uuid4(), company_id=company_id, code=code, name=name, parent_id=parent_id, level=level,
            account_type=account_type, normal_balance=balance, is_group=is_group,
            is_cash_equivalent=code.startswith("11"),
        )
        db.add(account)
        accounts[code] = account
        # The ORM otherwise inserts the account and its default mapping together
        # without an ordering dependency between these two models.
        db.flush()
        return account

    try:
        for code, (name, account_type) in ROOTS.items():
            ensure_account(code, name, account_type, None, True)
        fixed_assets = accounts["14"]
        ensure_account("1401", "تجهیزات و اثاثیه", "asset", fixed_assets, False)
        for purpose, (label, subsidiary_code, detail_code) in DEFAULT_ACCOUNTS.items():
            root = accounts[subsidiary_code[:2]]
            subsidiary = ensure_account(subsidiary_code, label, root.account_type, root, True)
            if purpose not in assigned:
                detail = ensure_account(detail_code, f"{label} عمومی", root.account_type, subsidiary, False)
                db.add(AccountDefault(company_id=company_id, purpose=purpose, account_id=detail.id))
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(409, "الگوی پایه با کدینگ شرکت تعارض دارد.") from error
    commit_chart(db)
    return chart_data(db, company_id, role)
