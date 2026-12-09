from datetime import date
from decimal import Decimal
from uuid import UUID, uuid4
import csv
from io import StringIO

from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user, get_db
from app.models.identity import User, Company, CompanyMember, Role
from app.models.accounting import (
    Contact,
    Account,
    FiscalPeriod,
    JournalEntry,
    JournalLine,
)
from app.models.finance import Invoice, InvoiceLine, Payment, BankMovement
from app.services import finance
from app.services.finance import Posting, InvoiceItem, FinanceError
from app.schemas.financial import JournalIn
from app.api.idempotency import financial_mutation
from app.models.ledger_control import MutationReceipt
from fastapi.encoders import jsonable_encoder
from app.services.ledger import LedgerError

router = APIRouter(
    prefix="/api/v1/companies/{company_id}/finance",
    tags=["Financial modules"],
    dependencies=[Depends(financial_mutation)],
)
MANAGERS = {"owner", "admin"}
WRITERS = {"owner", "admin", "accountant"}


def access(db: Session, company_id: UUID, user: User, write=False):
    row = db.execute(
        select(Role.name)
        .select_from(CompanyMember)
        .join(Company, Company.id == CompanyMember.company_id)
        .outerjoin(
            Role, (Role.id == CompanyMember.role_id) & (Role.company_id == Company.id)
        )
        .where(
            Company.id == company_id,
            Company.is_active.is_(True),
            CompanyMember.user_id == user.id,
            CompanyMember.status == "active",
        )
    ).one_or_none()
    if not row:
        raise HTTPException(404, "شرکت یا عضویت فعال پیدا نشد.")
    role = row.name
    if role not in WRITERS | {"viewer"}:
        raise HTTPException(403, "برای این عضویت نقش مالی تعریف نشده است.")
    if write and role not in WRITERS:
        raise HTTPException(403, "دسترسی ثبت عملیات مالی ندارید.")
    db.info["audit_actor"] = user.id
    return role


def lock_company(db: Session, company_id: UUID):
    company = db.scalar(
        select(Company)
        .where(Company.id == company_id, Company.is_active.is_(True))
        .with_for_update()
    )
    if company is None:
        raise FinanceError("شرکت فعال پیدا نشد.")


def run_finance(db, fn):
    try:
        mutation = db.info.get("mutation")
        if mutation:
            lock_company(db, mutation["company"])
            receipt = db.get(MutationReceipt, (mutation["company"], mutation["key"]))
            if receipt:
                if (
                    receipt.actor_id != mutation["actor"]
                    or receipt.path != mutation["path"]
                    or receipt.payload_hash != mutation["hash"]
                ):
                    raise HTTPException(
                        409,
                        "شناسهٔ درخواست قبلاً برای عملیات یا اطلاعات دیگری استفاده شده است.",
                    )
                return receipt.result
        result = fn()
        if mutation:
            db.add(
                MutationReceipt(
                    company_id=mutation["company"],
                    key=mutation["key"],
                    actor_id=mutation["actor"],
                    path=mutation["path"],
                    payload_hash=mutation["hash"],
                    result=jsonable_encoder(result),
                )
            )
        db.commit()
        return result
    except HTTPException:
        db.rollback()
        raise
    except LedgerError as exc:
        db.rollback()
        raise HTTPException(422, str(exc)) from exc
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "اطلاعات با یک رکورد موجود تعارض دارد.") from exc


class PostingVersion(BaseModel):
    version: int = Field(strict=True, ge=1)


class PersonIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    contact_type: str = Field(pattern="^(customer|supplier|both|other)$")
    is_active: bool = True
    national_id: str | None = Field(default=None, max_length=20)
    phone: str | None = Field(default=None, max_length=30)
    email: str | None = Field(default=None, max_length=320)
    address: str | None = None


class PersonOut(PersonIn):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    is_active: bool


class InvoiceLineIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    quantity: Decimal = Field(gt=0)
    price: int = Field(ge=0, le=9_000_000_000_000_000)
    discount: int = Field(default=0, ge=0)
    account_id: UUID


class InvoiceIn(BaseModel):
    number: str = Field(min_length=1, max_length=40)
    contact_id: UUID
    issued_on: date
    due_date: date
    description: str = Field(min_length=1, max_length=400)
    lines: list[InvoiceLineIn] = Field(min_length=1, max_length=100)
    discount: int = Field(default=0, ge=0)
    tax_rate: Decimal = Field(default=Decimal("0"), ge=0, le=100)


class PaymentIn(BaseModel):
    invoice_id: UUID
    amount: int = Field(gt=0, le=9_000_000_000_000_000)
    booked_on: date
    method: str = Field(pattern="^(cash|bank)$")
    reference: str = Field(default="", max_length=80)


class CashIn(BaseModel):
    booked_on: date
    description: str = Field(min_length=1, max_length=400)
    amount: int = Field(gt=0, le=9_000_000_000_000_000)
    method: str = Field(pattern="^(cash|bank)$")


class BankImportIn(BaseModel):
    csv_text: str = Field(min_length=1, max_length=25000)


class BankMatchIn(BaseModel):
    journal_line_id: UUID


class PeriodIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=100)
    start_date: date
    end_date: date


@router.get("/periods")
def periods(
    company_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    access(db, company_id, user)
    rows = db.scalars(
        select(FiscalPeriod)
        .where(FiscalPeriod.company_id == company_id)
        .order_by(FiscalPeriod.start_date.desc())
    ).all()
    return [
        {
            "id": str(p.id),
            "name": p.name,
            "start_date": p.start_date,
            "end_date": p.end_date,
            "status": p.status,
        }
        for p in rows
    ]


@router.post("/periods", status_code=201)
def create_period(
    company_id: UUID,
    payload: PeriodIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if access(db, company_id, user) not in MANAGERS:
        raise HTTPException(403, "ایجاد دوره مالی فقط برای مالک یا مدیر مجاز است.")

    def action():
        lock_company(db, company_id)
        overlap = db.scalar(
            select(FiscalPeriod.id)
            .where(
                FiscalPeriod.company_id == company_id,
                FiscalPeriod.start_date <= payload.end_date,
                FiscalPeriod.end_date >= payload.start_date,
            )
            .limit(1)
        )
        if payload.start_date > payload.end_date or overlap:
            raise FinanceError("تاریخ‌های دوره نامعتبر یا با دوره دیگری هم‌پوشان است.")
        row = FiscalPeriod(company_id=company_id, **payload.model_dump(), status="open")
        db.add(row)
        db.flush()
        return {"id": str(row.id), "name": row.name, "status": row.status}

    return run_finance(db, action)


@router.get("/people", response_model=list[PersonOut])
def people(
    company_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    access(db, company_id, user)
    return db.scalars(
        select(Contact).where(Contact.company_id == company_id).order_by(Contact.name)
    ).all()


@router.post("/people", response_model=PersonOut, status_code=201)
def create_person(
    company_id: UUID,
    payload: PersonIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    access(db, company_id, user, True)
    row = Contact(company_id=company_id, **payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.patch("/people/{person_id}", response_model=PersonOut)
def update_person(
    company_id: UUID,
    person_id: UUID,
    payload: PersonIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    access(db, company_id, user, True)
    row = db.scalar(
        select(Contact).where(Contact.company_id == company_id, Contact.id == person_id)
    )
    if not row:
        raise HTTPException(404, "طرف حساب پیدا نشد.")
    for k, v in payload.model_dump().items():
        setattr(row, k, v)
    db.commit()
    db.refresh(row)
    return row


@router.get("/chart")
def chart(
    company_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    access(db, company_id, user)
    return finance.defaults_for(db, company_id) | {
        "accounts": [
            {
                "id": str(a.id),
                "code": a.code,
                "name": a.name,
                "type": a.account_type,
                "normal_balance": a.normal_balance,
                "level": a.level,
                "is_group": a.is_group,
                "is_active": a.is_active,
                "is_cash_equivalent": a.is_cash_equivalent,
                "requires_contact": a.requires_contact,
                "requires_project": a.requires_project,
                "requires_cost_center": a.requires_cost_center,
            }
            for a in db.scalars(
                select(Account)
                .where(Account.company_id == company_id)
                .order_by(Account.code)
            )
        ]
    }


@router.get("/documents")
def documents(
    company_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    access(db, company_id, user)
    rows = db.scalars(
        select(JournalEntry)
        .options(selectinload(JournalEntry.lines))
        .where(JournalEntry.company_id == company_id)
        .order_by(JournalEntry.entry_number.desc())
        .limit(250)
    ).all()
    return [
        {
            "id": str(e.id),
            "number": e.entry_number,
            "date": e.entry_date,
            "description": e.description,
            "status": e.status,
            "source_type": e.source_type,
            "version": e.version,
            "is_void": e.is_void,
            "review_note": e.review_note,
            "lines": [
                {
                    "account_id": str(l.account_id),
                    "contact_id": str(l.contact_id) if l.contact_id else None,
                    "project_id": str(l.project_id) if l.project_id else None,
                    "cost_center_id": str(l.cost_center_id)
                    if l.cost_center_id
                    else None,
                    "contract_id": str(l.contract_id) if l.contract_id else None,
                    "debit": l.debit,
                    "credit": l.credit,
                    "description": l.description,
                }
                for l in e.lines
            ],
        }
        for e in rows
    ]


@router.post("/documents", status_code=201)
def create_document(
    company_id: UUID,
    payload: JournalIn,
    post_immediately: bool = Query(default=False, alias="post"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    role = access(db, company_id, user, True)
    if post_immediately and role not in MANAGERS:
        raise HTTPException(403, "قطعی‌سازی فقط برای مدیر یا مالک مجاز است.")

    def action():
        lock_company(db, company_id)
        postings = [
            Posting(
                x.account_id,
                x.debit,
                x.credit,
                x.description,
                x.contact_id,
                x.project_id,
                x.cost_center_id,
                x.contract_id,
            )
            for x in payload.lines
        ]
        entry = finance.create_journal(
            db,
            company_id,
            user.id,
            payload.entry_date,
            payload.description,
            postings,
            post=post_immediately,
        )
        return {
            "id": str(entry.id),
            "number": entry.entry_number,
            "status": entry.status,
            "version": entry.version,
        }

    return run_finance(db, action)


@router.post("/documents/{entry_id}/post")
def post_document(
    company_id: UUID,
    entry_id: UUID,
    payload: PostingVersion,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if access(db, company_id, user, True) not in MANAGERS:
        raise HTTPException(403, "قطعی‌سازی فقط برای مدیر یا مالک مجاز است.")

    def action():
        lock_company(db, company_id)
        entry = db.scalar(
            select(JournalEntry).where(
                JournalEntry.company_id == company_id, JournalEntry.id == entry_id
            )
        )
        if not entry:
            raise FinanceError("سند پیدا نشد.")
        if entry.version != payload.version:
            raise HTTPException(
                409, "نسخه سند تغییر کرده است؛ آخرین نسخه را بررسی کنید."
            )
        finance.finalize_journal(db, company_id, user.id, entry)
        return {
            "id": str(entry.id),
            "number": entry.entry_number,
            "status": entry.status,
            "version": entry.version,
        }

    return run_finance(db, action)


def invoice_dict(db, row):
    paid = int(finance.total_settled(db, row.company_id, row.id) or 0)
    contact = db.scalar(
        select(Contact).where(
            Contact.company_id == row.company_id, Contact.id == row.contact_id
        )
    )
    return {
        "id": str(row.id),
        "direction": row.direction,
        "number": row.number,
        "contact_id": str(row.contact_id),
        "contact_name": contact.name if contact else "—",
        "issued_on": row.issued_on,
        "due_date": row.due_date,
        "description": row.description,
        "amount": row.amount,
        "tax": row.tax,
        "discount": row.discount,
        "posted": bool(row.journal_id),
        "paid": paid,
        "remaining": max(0, int(row.amount) - paid),
    }


@router.get("/invoices")
def invoices(
    company_id: UUID,
    direction: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    access(db, company_id, user)
    q = select(Invoice).where(Invoice.company_id == company_id)
    if direction in {"sale", "purchase"}:
        q = q.where(Invoice.direction == direction)
    return [
        invoice_dict(db, x)
        for x in db.scalars(q.order_by(Invoice.issued_on.desc())).all()
    ]


@router.post("/invoices/{direction}", status_code=201)
def create_invoice(
    company_id: UUID,
    direction: str,
    payload: InvoiceIn,
    post_immediately: bool = Query(default=False, alias="post"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    role = access(db, company_id, user, True)
    if post_immediately and role not in MANAGERS:
        raise HTTPException(403, "قطعی‌سازی فقط برای مدیر یا مالک مجاز است.")
    if direction not in {"sale", "purchase"}:
        raise HTTPException(404, "نوع فاکتور نامعتبر است.")

    def action():
        items = [
            InvoiceItem(x.title, x.quantity, x.price, x.discount, x.account_id)
            for x in payload.lines
        ]
        row = finance.new_invoice(
            db,
            company_id,
            user.id,
            direction,
            uuid4(),
            payload.number,
            payload.contact_id,
            payload.issued_on,
            payload.due_date,
            payload.description,
            items,
            payload.discount,
            payload.tax_rate,
        )
        if post_immediately:
            finance.issue_invoice(db, company_id, user.id, row)
        return invoice_dict(db, row)

    return run_finance(db, action)


@router.post("/invoices/{invoice_id}/post")
def post_invoice(
    company_id: UUID,
    invoice_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if access(db, company_id, user, True) not in MANAGERS:
        raise HTTPException(403, "ثبت قطعی عملیات فقط برای مدیر یا مالک مجاز است.")

    def action():
        lock_company(db, company_id)
        row = finance.invoice_detail(db, company_id, invoice_id)
        finance.issue_invoice(db, company_id, user.id, row)
        return invoice_dict(db, row)

    return run_finance(db, action)


@router.get("/payments")
def payments(
    company_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    access(db, company_id, user)
    rows = db.scalars(
        select(Payment)
        .where(Payment.company_id == company_id)
        .order_by(Payment.booked_on.desc())
    ).all()
    return [
        {
            "id": str(x.id),
            "invoice_id": str(x.invoice_id),
            "date": x.booked_on,
            "amount": x.amount,
            "reference": x.reference,
            "journal_id": str(x.journal_id),
        }
        for x in rows
    ]


@router.post("/payments", status_code=201)
def create_payment(
    company_id: UUID,
    payload: PaymentIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if access(db, company_id, user, True) not in MANAGERS:
        raise HTTPException(403, "ثبت قطعی عملیات فقط برای مدیر یا مالک مجاز است.")

    def action():
        lock_company(db, company_id)
        invoice = finance.invoice_detail(db, company_id, payload.invoice_id)
        finance.settle_invoice(
            db,
            company_id,
            user.id,
            invoice,
            uuid4(),
            payload.method,
            payload.amount,
            payload.booked_on,
            payload.reference,
        )
        return {
            "invoice_id": str(invoice.id),
            "amount": payload.amount,
            "status": "posted",
        }

    return run_finance(db, action)


@router.post("/{kind}")
def cash_operation(
    company_id: UUID,
    kind: str,
    payload: CashIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if access(db, company_id, user, True) not in MANAGERS:
        raise HTTPException(403, "ثبت قطعی عملیات فقط برای مدیر یا مالک مجاز است.")
    if kind not in {"expenses", "income"}:
        raise HTTPException(404, "عملیات نامعتبر است.")

    def action():
        lock_company(db, company_id)
        treasury = finance.needed_default(db, company_id, payload.method)
        category = finance.needed_default(
            db,
            company_id,
            "operating_expenses" if kind == "expenses" else "service_revenue",
        )
        if kind == "expenses":
            rows = [
                Posting(category, payload.amount),
                Posting(treasury, credit=payload.amount),
            ]
        else:
            rows = [
                Posting(treasury, payload.amount),
                Posting(category, credit=payload.amount),
            ]
        entry = finance.create_journal(
            db,
            company_id,
            user.id,
            payload.booked_on,
            payload.description,
            rows,
            source="expense" if kind == "expenses" else "income",
            post=True,
        )
        return {
            "journal_id": str(entry.id),
            "number": entry.entry_number,
            "status": "posted",
        }

    return run_finance(db, action)


@router.get("/banking")
def banking(
    company_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    access(db, company_id, user)
    rows = db.scalars(
        select(BankMovement)
        .where(BankMovement.company_id == company_id)
        .order_by(BankMovement.booked_on.desc())
    ).all()
    return [
        {
            "id": str(x.id),
            "account_id": str(x.account_id),
            "date": x.booked_on,
            "reference": x.reference,
            "amount": x.amount,
            "matched": bool(x.line_id),
            "journal_line_id": str(x.line_id) if x.line_id else None,
        }
        for x in rows
    ]


@router.post("/banking/import", status_code=201)
def import_bank(
    company_id: UUID,
    payload: BankImportIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    access(db, company_id, user, True)

    def action():
        defaults = finance.defaults_for(db, company_id)
        account = defaults.get("bank")
        if not account:
            raise FinanceError("ابتدا حساب پیش‌فرض بانک را در کدینگ تنظیم کنید.")
        reader = csv.DictReader(StringIO(payload.csv_text.strip()), strict=True)
        if set(reader.fieldnames or []) != {"date", "amount", "reference"}:
            raise FinanceError("سرستون‌ها باید date,amount,reference باشند.")
        count = 0
        for index, row in enumerate(reader, start=1):
            if index > 1000:
                raise FinanceError("در هر بار حداکثر ۱۰۰۰ گردش بانکی قابل ورود است.")
            try:
                booked = date.fromisoformat((row.get("date") or "").strip())
                amount = int((row.get("amount") or "").strip())
                ref = (row.get("reference") or "").strip()
            except (TypeError, ValueError) as exc:
                raise FinanceError(
                    f"اطلاعات تاریخ یا مبلغ در ردیف {index} معتبر نیست."
                ) from exc
            if not ref or not amount or abs(amount) > 9_000_000_000_000_000:
                raise FinanceError(
                    f"مبلغ و شناسه گردش در ردیف {index} الزامی و معتبر است."
                )
            existing = db.scalar(
                select(BankMovement).where(
                    BankMovement.company_id == company_id,
                    BankMovement.account_id == account,
                    BankMovement.reference == ref,
                )
            )
            if existing:
                continue
            db.add(
                BankMovement(
                    company_id=company_id,
                    account_id=account,
                    booked_on=booked,
                    amount=amount,
                    reference=ref,
                    created_by=user.id,
                )
            )
            count += 1
        return {"imported": count}

    return run_finance(db, action)


@router.get("/banking/{movement_id}/candidates")
def bank_match_candidates(
    company_id: UUID,
    movement_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    access(db, company_id, user)
    movement = db.scalar(
        select(BankMovement).where(
            BankMovement.company_id == company_id, BankMovement.id == movement_id
        )
    )
    if not movement:
        raise HTTPException(404, "گردش بانکی پیدا نشد.")
    rows = finance.bank_candidates(db, company_id, movement)
    result = []
    for line_id, entry_number in rows:
        line = db.scalar(
            select(JournalLine).where(
                JournalLine.company_id == company_id, JournalLine.id == line_id
            )
        )
        entry = db.scalar(
            select(JournalEntry).where(
                JournalEntry.company_id == company_id,
                JournalEntry.id == line.journal_entry_id,
            )
        )
        account = db.scalar(
            select(Account).where(
                Account.company_id == company_id, Account.id == line.account_id
            )
        )
        result.append(
            {
                "journal_line_id": str(line_id),
                "entry_number": entry_number,
                "entry_date": entry.entry_date,
                "description": entry.description,
                "account_name": account.name if account else "—",
                "debit": line.debit,
                "credit": line.credit,
            }
        )
    return result


@router.post("/banking/{movement_id}/match")
def match_bank(
    company_id: UUID,
    movement_id: UUID,
    payload: BankMatchIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    access(db, company_id, user, True)

    def action():
        lock_company(db, company_id)
        movement = db.scalar(
            select(BankMovement)
            .where(
                BankMovement.company_id == company_id, BankMovement.id == movement_id
            )
            .with_for_update()
        )
        if not movement:
            raise FinanceError("گردش بانکی پیدا نشد.")
        if movement.line_id:
            raise FinanceError("این گردش قبلاً تطبیق داده شده است.")
        valid = {x.id for x in finance.bank_candidates(db, company_id, movement)}
        if payload.journal_line_id not in valid:
            raise FinanceError("سند انتخابی با تاریخ، مبلغ یا حساب گردش مطابقت ندارد.")
        movement.line_id = payload.journal_line_id
        return {"id": str(movement.id), "matched": True}

    return run_finance(db, action)


@router.get("/reports/summary")
def financial_report(
    company_id: UUID,
    start: date | None = None,
    end: date | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    access(db, company_id, user)
    if start and end and end < start:
        raise HTTPException(422, "تاریخ پایان نمی‌تواند قبل از تاریخ شروع باشد.")
    balances = finance.report_balances(db, company_id, start, end)
    by_id = {row.id: row for row in balances}
    accounts = db.scalars(
        select(Account).where(Account.company_id == company_id).order_by(Account.code)
    ).all()
    result = []
    totals = {
        "debit": 0,
        "credit": 0,
        "asset": 0,
        "liability": 0,
        "equity": 0,
        "revenue": 0,
        "expense": 0,
    }
    for account in accounts:
        row = by_id.get(account.id)
        debit = int(row.debit or 0) if row else 0
        credit = int(row.credit or 0) if row else 0
        net = debit - credit
        totals["debit"] += debit
        totals["credit"] += credit
        totals[account.account_type] += (
            net if account.normal_balance == "debit" else -net
        )
        result.append(
            {
                "account_id": str(account.id),
                "code": account.code,
                "name": account.name,
                "account_type": account.account_type,
                "debit": debit,
                "credit": credit,
                "balance": net,
                "has_activity": bool(row),
            }
        )
    return {
        "start": start,
        "end": end,
        "accounts": result,
        "totals": totals,
        "trial_balance_difference": totals["debit"] - totals["credit"],
        "net_income": totals["revenue"] - totals["expense"],
    }
