from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from app.models.accounting import JournalEntry, JournalLine
from app.services import finance
from app.services.finance import FinanceError, InvoiceItem, Posting
from app.web import demo
from app.web.common import Db, Form, redirect
from app.web.finance_context import (
    data_values,
    day,
    identifier,
    operation,
    resolve_workspace,
)

router = APIRouter(include_in_schema=False)
DOCUMENTS = {"journal": "/accounting", "sale": "/sales", "purchase": "/purchases"}
TITLES = {"journal": "سند حسابداری", "sale": "فاکتور فروش", "purchase": "فاکتور خرید"}
JOURNAL_FIELDS = ("account", "description", "debit", "credit")
INVOICE_FIELDS = ("title", "quantity", "price", "discount", "account")
INVOICE_HEADER = ("number", "contact", "date", "due", "description", "discount", "tax")
STATUS = {"draft": "پیش‌نویس", "posted": "قطعی", "approved": "تأییدشده", "pending_approval": "منتظر تأیید"}


def allowed_accounts(ctx, kind):
    kinds = {"journal": None, "sale": ("revenue",), "purchase": ("asset", "expense")}
    return ctx.accounts(kinds[kind])


def read_lines(form, fields, minimum):
    columns = [form.getlist(f"line_{name}") for name in fields]
    if len(set(map(len, columns))) != 1 or len(columns[0]) > 25:
        raise FinanceError("تعداد و ساختار ردیف‌ها معتبر نیست.")
    lines = [dict(zip(fields, (str(value).strip()[:200] for value in row))) for row in zip(*columns)]
    while len(lines) < minimum:
        lines.append(dict.fromkeys(fields, ""))
    return lines


def blank_doc(ctx, kind):
    today = date.today()
    key = operation()
    if kind == "journal":
        fields = {"date": today.isoformat(), "description": ""}
        chart = finance.defaults_for(ctx.db, ctx.id)
        lines = [
            {"account": str(chart.get("bank", "")), "description": "", "debit": "", "credit": ""},
            {"account": str(chart.get("capital", "")), "description": "", "debit": "", "credit": ""},
        ]
    else:
        chart = finance.defaults_for(ctx.db, ctx.id)
        account = chart.get("service_revenue" if kind == "sale" else "operating_expenses", "")
        fields = {
            "date": today.isoformat(), "due": (today + timedelta(days=30)).isoformat(),
            "number": f"{'INV' if kind == 'sale' else 'PUR'}-{str(key)[:8]}", "contact": "",
            "description": "", "discount": "0", "tax": "0",
        }
        lines = [{"account": str(account), "title": "", "quantity": "1", "price": "", "discount": "0"}]
    return key, fields, lines


def journal_or_error(ctx, key):
    record = ctx.db.scalar(select(JournalEntry).where(JournalEntry.company_id == ctx.id, JournalEntry.id == key))
    if record is None:
        raise HTTPException(404, "سند پیدا نشد.")
    return record


def loaded_doc(ctx, kind, key):
    if kind == "journal":
        record = journal_or_error(ctx, key)
        fields = {"date": record.entry_date.isoformat(), "description": record.description}
        lines = [{
            "account": str(row.account_id), "description": row.description,
            "debit": ctx.form_money(row.debit), "credit": ctx.form_money(row.credit),
        } for row in record.lines]
        return record, fields, lines
    record = finance.invoice_detail(ctx.db, ctx.id, key)
    if record.direction != kind:
        raise HTTPException(404, "فاکتور پیدا نشد.")
    fields = {
        "date": record.issued_on.isoformat(), "due": record.due_date.isoformat(), "number": record.number,
        "contact": str(record.contact_id), "description": record.description,
        "discount": ctx.form_money(record.discount), "tax": record.tax_rate,
    }
    lines = [{
        "account": str(row.account_id), "title": row.title, "quantity": row.quantity,
        "price": ctx.form_money(row.price), "discount": ctx.form_money(row.discount),
    } for row in finance.invoice_items(ctx.db, ctx.id, key)]
    return record, fields, lines


def invoice_parameters(ctx, fields, lines):
    items = [
        InvoiceItem(
            line["title"],
            demo.amount(line["quantity"], fractional=True),
            ctx.read_money(line["price"]), ctx.read_money(line["discount"]),
            identifier(line["account"], "حساب هر ردیف فاکتور را انتخاب کنید."),
        )
        for line in lines if line["title"] or line["price"]
    ]
    rate = demo.amount(fields["tax"], fractional=True)
    if rate != rate.quantize(Decimal("0.0001")):
        raise FinanceError("نرخ مالیات حداکثر چهار رقم اعشار دارد.")
    return items, ctx.read_money(fields["discount"]), rate


def journal_parameters(ctx, lines):
    postings = [
        Posting(identifier(line["account"], "حساب هر ردیف سند را انتخاب کنید."),
                ctx.read_money(line["debit"]), ctx.read_money(line["credit"]), line["description"])
        for line in lines if line["debit"] or line["credit"]
    ]
    if any((row.debit > 0) == (row.credit > 0) for row in postings):
        raise FinanceError("هر ردیف سند باید فقط یک مبلغ بدهکار یا بستانکار داشته باشد.")
    return postings


def form_page(ctx, request, kind, *, form=None, key=None, record=None, error=None):
    prior, fields, lines = blank_doc(ctx, kind)
    key = key or prior
    if record is not None:
        _, fields, lines = loaded_doc(ctx, kind, key)

    journal = kind == "journal"
    minimum = 2 if journal else 1
    line_fields = JOURNAL_FIELDS if journal else INVOICE_FIELDS
    action = form.get("action") if form is not None else None
    if form is not None:
        fields = data_values(form, ("date", "description") if journal else INVOICE_HEADER)
        try:
            lines = read_lines(form, line_fields, minimum)
        except FinanceError as problem:
            error = str(problem)
        if action == "add" and len(lines) < 25:
            lines.append(dict.fromkeys(line_fields, ""))
        if isinstance(action, str) and action.startswith("remove:") and len(lines) > minimum:
            index = action.removeprefix("remove:")
            if index.isdigit() and int(index) < len(lines):
                lines.pop(int(index))

    totals = []
    try:
        if journal:
            debit = sum(ctx.read_money(row["debit"]) for row in lines)
            credit = sum(ctx.read_money(row["credit"]) for row in lines)
            totals = [("جمع بدهکار", debit), ("جمع بستانکار", credit), ("اختلاف", debit - credit)]
        elif record or action in ("calculate", "save"):
            items, discount, tax_rate = invoice_parameters(ctx, fields, lines)
            if items:
                nets, tax = finance.price_invoice(items, discount, tax_rate)
                totals = [("خالص اقلام", sum(nets)), ("مالیات نمونه", tax), ("مبلغ نهایی", sum(nets) + tax)]
    except ValueError as problem:
        error = error or str(problem)

    return ctx.show(
        request, "finance_document.html", TITLES[kind],
        kind=kind, base=DOCUMENTS[kind], fields=fields, lines=lines, key=key, record=record, minimum=minimum,
        line_fields=line_fields, accounts=allowed_accounts(ctx, kind), totals=totals, error=error,
        status_code=422 if error else 200, contacts=ctx.contacts("customer" if kind == "sale" else "supplier"),
        editable=(
            ctx.can_write and (not record or
            (journal and record.source_type == "manual" and record.status == "draft") or
            (not journal and not record.journal_id))
        ),
        posted=bool(record and (record.status == "posted" if journal else record.journal_id)),
        status=STATUS.get(record.status, record.status) if record and journal else
               ("قطعی" if record and record.journal_id else "پیش‌نویس"),
        notice="ذخیره شد." if request.query_params.get("saved") else None,
    )


def replace_manual(ctx, record, fields, postings):
    if record.status != "draft" or record.source_type != "manual":
        raise FinanceError("ویرایش فقط برای پیش‌نویس سند دستی ممکن است.")
    if len(postings) < 2 or not fields["description"]:
        raise FinanceError("شرح سند و دو ردیف معتبر لازم است.")
    booked_on = day(fields["date"])
    period = finance.fiscal_period(ctx.db, ctx.id, booked_on)
    for posting in postings:
        finance.account_for(ctx.db, ctx.id, posting.account)
    ctx.db.execute(delete(JournalLine).where(
        JournalLine.company_id == ctx.id, JournalLine.journal_entry_id == record.id,
    ))
    record.entry_date, record.fiscal_period_id, record.description = booked_on, period.id, fields["description"]
    ctx.db.add_all([
        JournalLine(
            company_id=ctx.id, journal_entry_id=record.id, line_number=index, account_id=row.account,
            debit=row.debit, credit=row.credit, description=row.name,
        )
        for index, row in enumerate(postings, 1)
    ])
    return record


def save_document(ctx, request, kind, form, existing=None):
    key = existing
    record = None
    try:
        if existing:
            record, _, _ = loaded_doc(ctx, kind, existing)
        key = key or operation(form.get("key"))
        if form.get("action") != "save":
            return form_page(ctx, request, kind, form=form, key=key, record=record)
        ctx.lock_for_write()
        if existing:
            ctx.db.refresh(record)
        if kind == "journal":
            fields = data_values(form, ("date", "description"))
            postings = journal_parameters(ctx, read_lines(form, JOURNAL_FIELDS, 2))
            if record:
                record = replace_manual(ctx, record, fields, postings)
            else:
                record = finance.create_journal(
                    ctx.db, ctx.id, ctx.user.id, day(fields["date"]), fields["description"],
                    postings, operation_id=key,
                )
        else:
            fields = data_values(form, INVOICE_HEADER)
            items, discount, tax = invoice_parameters(ctx, fields, read_lines(form, INVOICE_FIELDS, 1))
            issued_on, due_date = day(fields["date"]), day(fields["due"])
            contact = identifier(fields["contact"], "طرف حساب را انتخاب کنید.")
            record = finance.new_invoice(
                ctx.db, ctx.id, ctx.user.id, kind, key, fields["number"][:40], contact,
                issued_on, due_date, fields["description"], items, discount, tax, edit=bool(record),
            )
        ctx.db.commit()
    except (ValueError, IntegrityError) as problem:
        ctx.db.rollback()
        reason = "شمارهٔ سند تکراری است یا داده‌ها با سند موجود سازگار نیستند." if isinstance(problem, IntegrityError) else str(problem)
        if existing:
            record, _, _ = loaded_doc(ctx, kind, existing)
        return form_page(ctx, request, kind, form=form, key=key, record=record, error=reason)
    return redirect(f"{DOCUMENTS[kind]}/{record.id}?saved=1")


def doc_list(ctx, request, kind):
    base = DOCUMENTS[kind]
    if kind == "journal":
        entries = ctx.db.scalars(select(JournalEntry).where(
            JournalEntry.company_id == ctx.id,
        ).order_by(JournalEntry.entry_number.desc())).all()
        headers = ("شماره", "تاریخ میلادی", "شرح", "وضعیت")
        rows = [([entry.entry_number, entry.entry_date, entry.description, STATUS.get(entry.status, entry.status)],
                 f"{base}/{entry.id}") for entry in entries]
    else:
        invoices = finance.open_invoices(ctx.db, ctx.id, kind)
        headers = ("شماره", "طرف حساب", "تاریخ میلادی", "مبلغ", "مانده", "وضعیت")
        rows = [
            ([doc.number, contact, doc.issued_on, ctx.money(doc.amount), ctx.money(doc.amount - paid),
              "قطعی" if doc.journal_id else "پیش‌نویس"], f"{base}/{doc.id}")
            for doc, contact, paid in invoices
        ]
    return ctx.show(
        request, "finance_table.html", TITLES[kind] + "‌ها",
        headers=headers, rows=rows, action=(f"{base}/new", "ثبت جدید") if ctx.can_write else None,
    )


@router.get("/accounting")
@router.get("/sales")
@router.get("/purchases")
def list_docs(request: Request, db: Db):
    ctx = resolve_workspace(request, db)
    kind = next(kind for kind, path in DOCUMENTS.items() if path == request.url.path)
    return doc_list(ctx, request, kind) if ctx else demo.workspace(request, request.url.path[1:])


@router.get("/accounting/new")
@router.get("/sales/new")
@router.get("/purchases/new")
def new_doc(request: Request, db: Db):
    ctx = resolve_workspace(request, db)
    kind = next(kind for kind, path in DOCUMENTS.items() if path + "/new" == request.url.path)
    if ctx:
        if not ctx.can_write:
            raise HTTPException(403, "امکان ایجاد پیش‌نویس برای این نقش وجود ندارد.")
        return form_page(ctx, request, kind)
    if kind == "purchase":
        return redirect("/accounting/chart")
    return demo.document(request, "journal" if kind == "journal" else "invoice")


@router.post("/accounting/new")
@router.post("/sales/new")
@router.post("/purchases/new")
def create_doc(request: Request, db: Db, form: Form):
    ctx = resolve_workspace(request, db)
    kind = next(kind for kind, path in DOCUMENTS.items() if path + "/new" == request.url.path)
    if ctx:
        if not ctx.can_write:
            raise HTTPException(403, "امکان ایجاد پیش‌نویس برای این نقش وجود ندارد.")
        return save_document(ctx, request, kind, form)
    if kind == "purchase":
        raise HTTPException(401, "ابتدا وارد شرکت شوید.")
    return demo.document(request, "journal" if kind == "journal" else "invoice", form)


@router.get("/accounting/{key}")
@router.get("/sales/{key}")
@router.get("/purchases/{key}")
def view_doc(request: Request, key: UUID, db: Db):
    if not (ctx := resolve_workspace(request, db)):
        return redirect("/accounting/chart")
    kind = next(kind for kind, path in DOCUMENTS.items() if path == request.url.path.rsplit("/", 1)[0])
    try:
        record, _, _ = loaded_doc(ctx, kind, key)
    except FinanceError as error:
        raise HTTPException(404, str(error)) from error
    return form_page(ctx, request, kind, key=key, record=record)


@router.post("/accounting/{key}")
@router.post("/sales/{key}")
@router.post("/purchases/{key}")
def change_doc(request: Request, key: UUID, db: Db, form: Form):
    if not (ctx := resolve_workspace(request, db)):
        raise HTTPException(401, "ابتدا وارد شرکت شوید.")
    kind = next(kind for kind, path in DOCUMENTS.items() if path == request.url.path.rsplit("/", 1)[0])
    if form.get("action") != "post":
        if not ctx.can_write:
            raise HTTPException(403, "این نقش اجازه تغییر سند را ندارد.")
        return save_document(ctx, request, kind, form, existing=key)
    ctx.lock_for_write(post=True)
    try:
        record, _, _ = loaded_doc(ctx, kind, key)
    except FinanceError as error:
        raise HTTPException(404, str(error)) from error
    try:
        if kind == "journal":
            finance.finalize_journal(db, ctx.id, ctx.user.id, record)
        else:
            finance.issue_invoice(db, ctx.id, ctx.user.id, record)
        db.commit()
    except (FinanceError, IntegrityError) as problem:
        db.rollback()
        error = "ثبت قطعی با وضعیت فعلی سند سازگار نیست." if isinstance(problem, IntegrityError) else str(problem)
        return form_page(ctx, request, kind, key=key, record=record, error=error)
    return redirect(f"{DOCUMENTS[kind]}/{key}?saved=1")
