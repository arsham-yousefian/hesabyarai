import csv
from io import StringIO

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from app.api.routes.companies import add_company_member, list_company_members
from app.models.accounting import Account, Contact, FiscalPeriod, JournalEntry
from app.models.finance import BankMovement, Invoice, Payment
from app.schemas.identity import MembershipCreate
from app.services import finance
from app.services.finance import FinanceError, Posting
from app.web import demo
from app.web.common import Db, Form, redirect
from app.web.finance_context import day, identifier, operation, resolve_workspace

router = APIRouter(include_in_schema=False)
METHODS = (("bank", "بانک"), ("cash", "صندوق"))
PEOPLE = {
    "customer": "مشتری",
    "supplier": "تأمین‌کننده",
    "both": "مشتری و تأمین‌کننده",
    "other": "سایر",
}


def available_methods(ctx):
    configured = finance.defaults_for(ctx.db, ctx.id)
    return [(key, name) for key, name in METHODS if configured.get(key)]


def treasury_method(form):
    method = demo.form_value(form, "method")
    if method not in ("bank", "cash"):
        raise FinanceError("بانک یا صندوق را انتخاب کنید.")
    return method


def mark_result(ctx, request, section, error=None):
    if section == "receivables":
        return show_receivables(ctx, request, error)
    if section == "banking":
        return show_banking(ctx, request, error)
    if section == "people":
        return show_people(ctx, request, error)
    if section == "settings":
        return show_settings(ctx, request, error)
    return show_cash(ctx, request, section, error)


def apply(ctx, request, section, change, *, posting=False):
    ctx.lock_for_write(post=posting)
    try:
        target = change()
        ctx.db.commit()
    except (ValueError, IntegrityError, HTTPException) as problem:
        ctx.db.rollback()
        if isinstance(problem, HTTPException) and problem.status_code in (
            401,
            403,
            404,
        ):
            raise
        if isinstance(problem, IntegrityError):
            text = "عملیات تکراری است یا داده‌ها با سند موجود سازگار نیستند."
        else:
            text = (
                problem.detail if isinstance(problem, HTTPException) else str(problem)
            )
        return mark_result(ctx, request, section, text)
    return redirect(f"{target or '/' + section}?saved=1")


def show_people(ctx, request, error=None):
    rows = ctx.db.scalars(
        select(Contact).where(Contact.company_id == ctx.id).order_by(Contact.name)
    ).all()
    target = next(
        (r for r in rows if str(r.id) == request.query_params.get("edit")), None
    )
    return ctx.show(
        request,
        "finance_people.html",
        "اشخاص و طرف حساب‌ها",
        rows=rows,
        kinds=PEOPLE,
        target=target,
        error=error,
        status_code=422 if error else 200,
    )


@router.get("/people")
def people_page(request: Request, db: Db):
    ctx = resolve_workspace(request, db)
    return (
        show_people(ctx, request)
        if ctx
        else redirect("/login?next=" + request.url.path)
    )


@router.post("/people")
def add_person(request: Request, db: Db, form: Form):
    if not (ctx := resolve_workspace(request, db)):
        return redirect("/login?next=/people")

    def save():
        name = demo.form_value(form, "name")
        kind = demo.form_value(form, "kind")
        key = operation(form.get("key"))
        prior = db.get(Contact, key)
        if not name or kind not in PEOPLE:
            raise FinanceError("نام و نوع طرف حساب را مشخص کنید.")
        if prior and prior.company_id != ctx.id:
            raise FinanceError("طرف حساب در این شرکت پیدا نشد.")
        if prior and form.get("action") != "update":
            return
        if not prior:
            if form.get("action") == "update":
                raise FinanceError("طرف حساب پیدا نشد.")
            prior = Contact(id=key, company_id=ctx.id, name=name, contact_type=kind)
            db.add(prior)
        prior.name = name
        prior.contact_type = kind
        for attr, length in [
            ("phone", 30),
            ("national_id", 20),
            ("email", 320),
            ("address", 1000),
        ]:
            setattr(prior, attr, demo.form_value(form, attr, length) or None)
        prior.is_active = form.get("is_active") == "1"

    return apply(ctx, request, "people", save)


def show_cash(ctx, request, section, error=None):
    key = "expense" if section == "expenses" else "income"
    entries = ctx.db.scalars(
        select(JournalEntry)
        .where(
            JournalEntry.company_id == ctx.id,
            JournalEntry.source_type == key,
        )
        .options(selectinload(JournalEntry.lines))
        .order_by(JournalEntry.entry_number.desc())
    ).all()
    return ctx.show(
        request,
        "finance_cash.html",
        "هزینه‌ها" if key == "expense" else "درآمدها",
        section=section,
        entries=entries,
        methods=available_methods(ctx),
        error=error,
        status_code=422 if error else 200,
    )


@router.get("/expenses")
@router.get("/income")
def cash_page(request: Request, db: Db):
    ctx = resolve_workspace(request, db)
    section = request.url.path[1:]
    return (
        show_cash(ctx, request, section)
        if ctx
        else redirect("/login?next=" + request.url.path)
    )


@router.post("/expenses")
@router.post("/income")
def save_cash(request: Request, db: Db, form: Form):
    section = request.url.path[1:]
    if not (ctx := resolve_workspace(request, db)):
        return redirect("/login?next=/" + section)
    expense = section == "expenses"

    def save():
        value = ctx.read_money(form.get("amount", ""))
        note = demo.form_value(form, "title")
        if not note or not value:
            raise FinanceError("شرح و مبلغ را مشخص کنید.")
        treasury = finance.needed_default(db, ctx.id, treasury_method(form))
        category = finance.needed_default(
            db, ctx.id, "operating_expenses" if expense else "service_revenue"
        )
        rows = (
            [Posting(category, value), Posting(treasury, credit=value)]
            if expense
            else [
                Posting(treasury, value),
                Posting(category, credit=value),
            ]
        )
        finance.create_journal(
            db,
            ctx.id,
            ctx.user.id,
            day(form.get("date")),
            note,
            rows,
            source="expense" if expense else "income",
            operation_id=operation(form.get("key")),
            post=True,
        )

    return apply(ctx, request, section, save, posting=True)


def show_receivables(ctx, request, error=None):
    invoices = finance.open_invoices(ctx.db, ctx.id)
    outstanding = [
        row for row in invoices if row[0].journal_id and row[0].amount > row.paid
    ]
    payments = ctx.db.execute(
        select(Payment, Invoice.number, Invoice.direction, JournalEntry.entry_number)
        .select_from(Payment)
        .join(
            Invoice,
            (Invoice.id == Payment.invoice_id)
            & (Invoice.company_id == Payment.company_id),
        )
        .join(
            JournalEntry,
            (JournalEntry.id == Payment.journal_id)
            & (JournalEntry.company_id == Payment.company_id),
        )
        .where(
            Payment.company_id == ctx.id,
        )
        .order_by(Payment.booked_on.desc(), JournalEntry.entry_number.desc())
    ).all()
    return ctx.show(
        request,
        "finance_receivables.html",
        "دریافت و پرداخت",
        invoices=outstanding,
        payments=payments,
        methods=available_methods(ctx),
        receivable=sum(
            row[0].amount - row.paid
            for row in outstanding
            if row[0].direction == "sale"
        ),
        payable=sum(
            row[0].amount - row.paid
            for row in outstanding
            if row[0].direction == "purchase"
        ),
        error=error,
        status_code=422 if error else 200,
    )


@router.get("/receivables")
def receivables_page(request: Request, db: Db):
    ctx = resolve_workspace(request, db)
    return show_receivables(ctx, request) if ctx else redirect("/login?next=/receivables")


@router.post("/receivables")
def make_payment(request: Request, db: Db, form: Form):
    if not (ctx := resolve_workspace(request, db)):
        return redirect("/login?next=/receivables")

    def save():
        invoice = finance.invoice_detail(
            db, ctx.id, identifier(form.get("invoice"), "فاکتور را انتخاب کنید.")
        )
        finance.settle_invoice(
            db,
            ctx.id,
            ctx.user.id,
            invoice,
            operation(form.get("key")),
            treasury_method(form),
            ctx.read_money(form.get("amount", "")),
            day(form.get("date")),
            demo.form_value(form, "reference", 80),
        )

    return apply(ctx, request, "receivables", save, posting=True)


def show_banking(ctx, request, error=None):
    rows = ctx.db.execute(
        select(BankMovement, Account.name)
        .select_from(BankMovement)
        .join(
            Account,
            (Account.id == BankMovement.account_id)
            & (Account.company_id == BankMovement.company_id),
        )
        .where(BankMovement.company_id == ctx.id)
        .order_by(BankMovement.booked_on.desc(), BankMovement.reference)
    ).all()
    candidates = {
        row.id: finance.bank_candidates(ctx.db, ctx.id, row)
        for row, _ in rows
        if not row.line_id
    }
    return ctx.show(
        request,
        "finance_bank.html",
        "بانک و مغایرت‌گیری",
        rows=rows,
        candidates=candidates,
        can_import=bool(finance.defaults_for(ctx.db, ctx.id).get("bank")),
        error=error,
        status_code=422 if error else 200,
    )


def parse_statement(ctx, text):
    reader = csv.DictReader(StringIO(text.strip()), strict=True)
    if not reader.fieldnames or set(reader.fieldnames) != {
        "date",
        "amount",
        "reference",
    }:
        raise FinanceError("سرستون‌های CSV باید date,amount,reference باشند.")
    rows = []
    for row in reader:
        if len(rows) == 100:
            raise FinanceError("هر فایل آزمایشی حداکثر ۱۰۰ گردش دارد.")
        if None in row or not all(isinstance(value, str) for value in row.values()):
            raise FinanceError("هر خط CSV باید سه ستون داشته باشد.")
        reference = row["reference"].strip()
        raw = row["amount"].strip().replace("−", "-")
        value = ctx.read_money(raw.removeprefix("-")) * (
            -1 if raw.startswith("-") else 1
        )
        if not reference or len(reference) > 80 or not value:
            raise FinanceError("هر گردش به مبلغ غیرصفر و شناسه معتبر نیاز دارد.")
        rows.append((day(row["date"]), value, reference))
    if not rows:
        raise FinanceError("گردشی برای ورود وجود ندارد.")
    return rows


@router.get("/banking")
def bank_page(request: Request, db: Db):
    ctx = resolve_workspace(request, db)
    return show_banking(ctx, request) if ctx else redirect("/login?next=/banking")


@router.post("/banking")
def bank_change(request: Request, db: Db, form: Form):
    if not (ctx := resolve_workspace(request, db)):
        return redirect("/login?next=/banking")

    def save():
        if form.get("action") == "match":
            movement = db.scalar(
                select(BankMovement).where(
                    BankMovement.company_id == ctx.id,
                    BankMovement.id == identifier(form.get("movement")),
                )
            )
            chosen = identifier(form.get("line"), "سند پیشنهادی را انتخاب کنید.")
            if not movement:
                raise FinanceError("گردش بانکی پیدا نشد.")
            if movement.line_id == chosen:
                return
            if chosen not in {
                row.id for row in finance.bank_candidates(db, ctx.id, movement)
            }:
                raise FinanceError(
                    "تاریخ، مبلغ یا حساب گردش با سند انتخابی مطابقت ندارد."
                )
            movement.line_id = chosen
            return
        account = finance.needed_default(db, ctx.id, "bank")
        raw = str(form.get("csv", ""))
        if len(raw) > 25000:
            raise FinanceError("متن CSV بزرگ است.")
        try:
            rows = parse_statement(ctx, raw)
        except csv.Error as error:
            raise FinanceError("ساختار CSV نامعتبر است.") from error
        refs = {row[2] for row in rows}
        existing = {
            row.reference: (row.booked_on, row.amount)
            for row in db.scalars(
                select(BankMovement).where(
                    BankMovement.company_id == ctx.id,
                    BankMovement.account_id == account,
                    BankMovement.reference.in_(refs),
                )
            )
        }
        for booked_on, value, reference in rows:
            if reference in existing:
                if existing[reference] != (booked_on, value):
                    raise FinanceError("شناسهٔ تکراری برای دو گردش متفاوت وارد شده است.")
                continue
            existing[reference] = (booked_on, value)
            db.add(
                BankMovement(
                    company_id=ctx.id,
                    account_id=account,
                    booked_on=booked_on,
                    reference=reference,
                    amount=value,
                    created_by=ctx.user.id,
                )
            )

    return apply(ctx, request, "banking", save, posting=True)


def show_settings(ctx, request, error=None):
    periods = ctx.db.scalars(
        select(FiscalPeriod)
        .where(FiscalPeriod.company_id == ctx.id)
        .order_by(FiscalPeriod.start_date.desc())
    ).all()
    members = list_company_members(ctx.id, ctx.db, ctx.user) if ctx.can_post else []
    return ctx.show(
        request,
        "finance_settings.html",
        "تنظیمات شرکت",
        error=error,
        status_code=422 if error else 200,
        periods=periods,
        members=members,
    )


@router.get("/settings")
def settings_page(request: Request, db: Db):
    ctx = resolve_workspace(request, db)
    return (
        show_settings(ctx, request)
        if ctx
        else redirect("/login?next=" + request.url.path)
    )


@router.post("/settings")
def save_settings(request: Request, db: Db, form: Form):
    if not (ctx := resolve_workspace(request, db)):
        raise HTTPException(401, "ابتدا وارد شرکت شوید.")

    def save():
        if form.get("type") == "member":
            try:
                payload = MembershipCreate(
                    email=demo.form_value(form, "email", 320),
                    role=demo.form_value(form, "role"),
                )
            except ValueError as error:
                raise FinanceError("ایمیل و نقش عضو را بررسی کنید.") from error
            add_company_member(ctx.id, payload, db, ctx.user)
        else:
            name = demo.form_value(form, "name", 100)
            start, end = day(form.get("start")), day(form.get("end"))
            collision = db.scalar(
                select(FiscalPeriod.id)
                .where(
                    FiscalPeriod.company_id == ctx.id,
                    FiscalPeriod.start_date <= end,
                    FiscalPeriod.end_date >= start,
                )
                .limit(1)
            )
            if not name or start > end or collision:
                raise FinanceError(
                    "نام و تاریخ‌های دوره را بررسی کنید. دوره‌های مالی نباید هم‌پوشانی داشته باشند."
                )
            db.add(
                FiscalPeriod(
                    company_id=ctx.id,
                    name=name,
                    start_date=start,
                    end_date=end,
                    status="open",
                )
            )

    return apply(ctx, request, "settings", save, posting=True)
