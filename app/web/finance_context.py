from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.chart import chart_role
from app.api.routes.companies import list_my_companies
from app.models.accounting import Account, Contact
from app.models.identity import Company, User
from app.schemas.chart import LOCAL_DIGITS
from app.services.finance import FinanceError
from app.web.common import COMPANY_COOKIE, current_user, format_fa, render, uuid_or_none
from app.web.demo import amount, form_value

POSTERS = {"owner", "admin"}
WRITERS = POSTERS | {"accountant"}


@dataclass
class Workspace:
    db: Session
    user: User
    company: Company
    role: str

    @property
    def id(self):
        return self.company.id

    @property
    def can_post(self):
        return self.role in POSTERS

    @property
    def can_write(self):
        return self.role in WRITERS

    @property
    def factor(self):
        return 10 if self.company.currency_code == "IRR" else 1

    @property
    def unit(self):
        return "تومان" if self.factor == 10 else self.company.currency_code

    def money(self, value):
        return format_fa(self.form_money(value))

    def form_money(self, value):
        amount = Decimal(value) / self.factor
        return int(amount) if amount == amount.to_integral_value() else amount

    def read_money(self, value):
        value = amount(str(value), fractional=self.factor == 10) * self.factor
        if value != value.to_integral_value():
            raise FinanceError("دقت مبلغ حداکثر یک رقم اعشار برای تومان است.")
        return int(value)

    def lock_for_write(self, *, post=False):
        if not (self.can_post if post else self.can_write):
            raise HTTPException(403, "نقش شما اجازه انجام این عملیات را ندارد.")
        company = self.db.scalar(select(Company).where(
            Company.id == self.id, Company.is_active.is_(True),
        ).with_for_update())
        if company is None:
            raise HTTPException(404, "شرکت فعال پیدا نشد.")
        self.role = chart_role(self.db, self.id, self.user.id)
        if not (self.can_post if post else self.can_write):
            raise HTTPException(403, "نقش شما اجازه انجام این عملیات را ندارد.")

    def accounts(self, kinds=None):
        query = select(Account).where(
            Account.company_id == self.id, Account.is_active.is_(True), Account.is_group.is_(False),
        )
        if kinds:
            query = query.where(Account.account_type.in_(kinds))
        return self.db.scalars(query.order_by(Account.code)).all()

    def contacts(self, kind=None):
        query = select(Contact).where(Contact.company_id == self.id, Contact.is_active.is_(True))
        if kind:
            query = query.where(Contact.contact_type.in_((kind, "both")))
        return self.db.scalars(query.order_by(Contact.name)).all()

    def show(self, request, template, title, **values):
        values.setdefault("notice", "عملیات ذخیره شد." if request.query_params.get("saved") else None)
        return render(
            request, template, title, organization=self.company, finance=self,
            today=date.today().isoformat(), operation_key=uuid4(), **values,
        )


def resolve_workspace(request, db):
    user = current_user(request, db)
    if not user:
        return None
    companies = list_my_companies(db, user)
    active = uuid_or_none(request.cookies.get(COMPANY_COOKIE))
    company = next((company for company in companies if company.id == active), next(iter(companies), None))
    if not company:
        return None
    return Workspace(db, user, company, chart_role(db, company.id, user.id))


def day(value):
    cleaned = str(value).strip().translate(LOCAL_DIGITS)
    try:
        return date.fromisoformat(cleaned)
    except ValueError as error:
        raise FinanceError("تاریخ میلادی معتبر وارد کنید.") from error


def identifier(value, message="شناسهٔ عملیات معتبر نیست."):
    result = uuid_or_none(value)
    if result is None:
        raise FinanceError(message)
    return result


def operation(value=None):
    if value is None:
        return uuid4()
    return identifier(value)


def data_values(form, names):
    return {name: form_value(form, name, 400) for name in names}
