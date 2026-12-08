from datetime import date, timedelta
from decimal import Decimal
from secrets import token_urlsafe
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import select

from app.api.routes import auth, chart, companies
from app.core.config import settings
from app.models.accounting import Contact, JournalEntry
from app.models.identity import User
from app.schemas.identity import CompanyCreate, UserRegister
from app.services.finance import (
    InvoiceItem,
    Posting,
    create_journal,
    defaults_for,
    ensure_demo_setup,
    issue_invoice,
    new_invoice,
    settle_invoice,
)
from app.web.common import (
    AUTH_COOKIE,
    COMPANY_COOKIE,
    Db,
    Form,
    current_user,
    redirect,
    set_private_cookie,
)

router = APIRouter(include_in_schema=False)


def seed_activity(db, company_id, user_id):
    chart.chart_role(db, company_id, user_id, write=True)
    ensure_demo_setup(db, company_id)
    if db.scalar(select(JournalEntry.id).where(JournalEntry.company_id == company_id).limit(1)):
        db.commit()
        return
    defaults = defaults_for(db, company_id)
    contacts = {item.contact_type: item.id for item in db.scalars(
        select(Contact).where(Contact.company_id == company_id),
    )}
    now = date.today()
    create_journal(
        db, company_id, user_id, now, "موجودی افتتاحیه آزمایشی",
        [Posting(defaults["bank"], debit=250_000_000), Posting(defaults["capital"], credit=250_000_000)],
        source="opening", post=True,
    )
    for kind, number, contact, line in (
        ("sale", "INV-DEMO-1", "customer", InvoiceItem("خدمات نمونه", Decimal(1), 50_000_000, 0, defaults["service_revenue"])),
        ("purchase", "PUR-DEMO-1", "supplier", InvoiceItem("تدارکات نمونه", Decimal(1), 18_000_000, 0, defaults["operating_expenses"])),
    ):
        invoice = new_invoice(
            db, company_id, user_id, kind, uuid4(), number, contacts[contact],
            now, now + timedelta(days=14), "داده ساختگی برای تست دستی", [line], 0,
            Decimal(10) if kind == "sale" else Decimal(0),
        )
        issue_invoice(db, company_id, user_id, invoice)
        if kind == "sale":
            settle_invoice(db, company_id, user_id, invoice, uuid4(), "bank", 5_000_000, now, "DEMO-RCV-1")
    db.commit()


@router.post("/try-demo")
def try_demo(request: Request, _: Form, db: Db):
    if not settings.demo_mode:
        raise HTTPException(404, "محیط آزمایشی فعال نیست.")
    previous = current_user(request, db)
    if previous and previous.email.startswith("demo-") and previous.email.endswith("@example.test"):
        existing = companies.list_my_companies(db, previous)
        if existing:
            company = existing[0]
            seed_activity(db, company.id, previous.id)
            response = redirect("/dashboard")
            set_private_cookie(response, request, COMPANY_COOKIE, str(company.id))
            return response

    account_user, account_token = auth.create_registered_user(
        UserRegister(
            email=f"demo-{uuid4().hex}@example.test",
            full_name="کاربر آزمایشی حساب‌یار",
            password=token_urlsafe(32),
        ),
        db,
    )
    company = companies.create_company(CompanyCreate(name="شرکت آزمایشی آبان"), db, account_user)
    chart.seed_chart(company.id, db, account_user)
    seed_activity(db, company.id, account_user.id)
    response = redirect("/dashboard")
    set_private_cookie(response, request, AUTH_COOKIE, account_token.access_token, account_token.expires_in)
    set_private_cookie(response, request, COMPANY_COOKIE, str(company.id))
    return response
