from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID, uuid4

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models.accounting import (
    Account,
    AccountDefault,
    Contact,
    FiscalPeriod,
    JournalEntry,
    JournalLine,
)
from app.models.finance import BankMovement, Invoice, InvoiceLine, Payment
from app.services.accounting import AccountingValidationError, post_entry
from app.services.chart_template import DEFAULT_ACCOUNTS

MAX_AMOUNT = 10**16


class FinanceError(ValueError):
    pass


@dataclass(frozen=True)
class Posting:
    account: UUID
    debit: int = 0
    credit: int = 0
    name: str = ""
    contact: UUID | None = None


@dataclass(frozen=True)
class InvoiceItem:
    title: str
    quantity: Decimal
    price: int
    discount: int
    account: UUID


def account_for(db, company_id, account_id, expected=None):
    account = db.scalar(select(Account).where(
        Account.company_id == company_id, Account.id == account_id,
        Account.is_active.is_(True), Account.is_group.is_(False),
    ))
    if not account or (expected and account.account_type not in expected):
        raise FinanceError("حساب انتخاب‌شده برای این عملیات معتبر نیست.")
    return account


def defaults_for(db, company_id):
    return dict(db.execute(select(AccountDefault.purpose, AccountDefault.account_id).where(
        AccountDefault.company_id == company_id,
    )).all())


def needed_default(db, company_id, purpose):
    account_id = db.get(AccountDefault, (company_id, purpose))
    if not account_id:
        raise FinanceError(f"ابتدا حساب پیش‌فرض «{DEFAULT_ACCOUNTS[purpose][0]}» را در کدینگ تعیین کنید.")
    return account_for(db, company_id, account_id.account_id).id


def fiscal_period(db, company_id, booked_on):
    periods = db.scalars(select(FiscalPeriod).where(
        FiscalPeriod.company_id == company_id,
        FiscalPeriod.start_date <= booked_on, FiscalPeriod.end_date >= booked_on,
    )).all()
    if len(periods) != 1 or periods[0].status != "open":
        raise FinanceError("برای این تاریخ یک دورهٔ مالی باز در تنظیمات تعریف کنید.")
    return periods[0]


def ensure_demo_setup(db, company_id):
    year = date.today().year
    if not db.scalar(select(FiscalPeriod.id).where(FiscalPeriod.company_id == company_id).limit(1)):
        db.add(FiscalPeriod(
            company_id=company_id, name=f"دورهٔ آزمایشی {year}",
            start_date=date(year, 1, 1), end_date=date(year, 12, 31), status="open",
        ))
    if not db.scalar(select(Contact.id).where(Contact.company_id == company_id).limit(1)):
        db.add_all([
            Contact(company_id=company_id, name="مشتری آزمایشی رایان", contact_type="customer"),
            Contact(company_id=company_id, name="تأمین‌کننده آزمایشی سپهر", contact_type="supplier"),
        ])
    db.flush()


def create_journal(db, company_id, actor, booked_on, description, postings, *,
                   source="manual", source_id=None, operation_id=None, post=False):
    if operation_id:
        previous = db.get(JournalEntry, operation_id)
        if previous:
            if previous.company_id != company_id or previous.source_type != source:
                raise FinanceError("شناسهٔ عملیات معتبر نیست.")
            return previous
    period = fiscal_period(db, company_id, booked_on)
    if not description.strip() or len(postings) < 2:
        raise FinanceError("شرح سند و دست‌کم دو ردیف معتبر لازم است.")
    account_ids = {row.account for row in postings}
    valid_ids = set(db.scalars(select(Account.id).where(
        Account.company_id == company_id, Account.id.in_(account_ids),
        Account.is_active.is_(True), Account.is_group.is_(False),
    )))
    if valid_ids != account_ids:
        raise FinanceError("تمام ردیف‌ها باید حساب فعال و قابل ثبت از همین شرکت داشته باشند.")
    if any((row.debit > 0) == (row.credit > 0) or not (
        0 <= row.debit <= MAX_AMOUNT and 0 <= row.credit <= MAX_AMOUNT
    ) for row in postings):
        raise FinanceError("در هر ردیف فقط یکی از ستون‌های بدهکار یا بستانکار باید مبلغ مثبت داشته باشد.")
    last = db.scalar(select(func.max(JournalEntry.entry_number)).where(JournalEntry.company_id == company_id))
    # Callers lock the company row before allocating a journal number.
    entry = JournalEntry(
        id=operation_id or uuid4(), company_id=company_id, fiscal_period_id=period.id,
        entry_number=(last or 0) + 1, entry_date=booked_on, description=description,
        status="draft", created_by=actor, source_type=source, source_id=source_id,
    )
    db.add(entry)
    db.flush()
    db.add_all([
        JournalLine(
            company_id=company_id, journal_entry_id=entry.id, line_number=index,
            account_id=row.account, contact_id=row.contact, debit=row.debit, credit=row.credit,
            description=row.name,
        )
        for index, row in enumerate(postings, 1)
    ])
    db.flush()
    return finalize_journal(db, company_id, actor, entry) if post else entry


def finalize_journal(db, company_id, actor, entry):
    if entry.status == "posted":
        return entry
    entry.approved_by = actor
    try:
        return post_entry(db, company_id=company_id, entry_id=entry.id)
    except AccountingValidationError as error:
        raise FinanceError("سند باید متوازن باشد و حساب‌ها و دورهٔ مالی آن معتبر و فعال باشند.") from error


def invoice_detail(db, company_id, invoice_id):
    invoice = db.scalar(select(Invoice).where(Invoice.id == invoice_id, Invoice.company_id == company_id))
    if invoice is None:
        raise FinanceError("فاکتور پیدا نشد.")
    return invoice


def invoice_items(db, company_id, invoice_id):
    return db.scalars(select(InvoiceLine).where(
        InvoiceLine.company_id == company_id, InvoiceLine.invoice_id == invoice_id,
    ).order_by(InvoiceLine.position)).all()


def rounded(value):
    return int(Decimal(value).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def price_invoice(items, discount, tax_rate):
    if not items or not 0 <= tax_rate <= 100 or not 0 <= discount <= MAX_AMOUNT:
        raise FinanceError("اقلام، تخفیف یا نرخ مالیات را بررسی کنید.")
    nets = []
    for item in items:
        if not item.title or not 0 < item.quantity <= 10**10 or not 0 <= item.price <= MAX_AMOUNT:
            raise FinanceError("عنوان، تعداد و قیمت ردیف را بررسی کنید.")
        gross = rounded(item.quantity * item.price)
        if not 0 <= item.discount <= gross:
            raise FinanceError("تخفیف ردیف نمی‌تواند از مبلغ آن بیشتر باشد.")
        nets.append(gross - item.discount)
    net = sum(nets) - discount
    if net <= 0 or net > MAX_AMOUNT:
        raise FinanceError("مبلغ خالص فاکتور باید مثبت و در محدودهٔ مجاز باشد.")

    # Allocate the header discount using integer arithmetic, with the largest
    # fractional remainders getting the remaining rials.
    base = sum(nets)
    shares = [divmod(discount * part, base) for part in nets]
    allocated = [value for value, _ in shares]
    remaining = discount - sum(allocated)
    order = sorted(range(len(nets)), key=lambda index: -shares[index][1])
    for index in order[:remaining]:
        allocated[index] += 1
    tax = rounded(Decimal(net) * tax_rate / 100)
    return [part - share for part, share in zip(nets, allocated)], tax


def new_invoice(db, company_id, actor, direction, operation_id, number, contact_id,
                issued_on, due_date, description, items, discount, tax_rate, *, edit=False):
    existing = db.get(Invoice, operation_id)
    if existing and not edit:
        if existing.company_id == company_id and existing.direction == direction:
            return existing
        raise FinanceError("شناسهٔ فاکتور معتبر نیست.")
    expected_contact = "customer" if direction == "sale" else "supplier"
    contact = db.scalar(select(Contact).where(
        Contact.id == contact_id, Contact.company_id == company_id, Contact.is_active.is_(True),
        Contact.contact_type.in_((expected_contact, "both")),
    ))
    if not contact or not number or due_date < issued_on:
        raise FinanceError("طرف حساب، شماره فاکتور و تاریخ سررسید را بررسی کنید.")
    expected = ("revenue",) if direction == "sale" else ("expense", "asset")
    for item in items:
        account_for(db, company_id, item.account, expected)
    nets, tax = price_invoice(items, discount, tax_rate)
    values = {
        "number": number, "contact_id": contact.id, "issued_on": issued_on, "due_date": due_date,
        "description": description, "amount": sum(nets) + tax, "tax": tax, "tax_rate": tax_rate, "discount": discount,
    }
    if edit:
        if existing is None or existing.company_id != company_id or existing.direction != direction or existing.journal_id:
            raise FinanceError("ویرایش فقط برای پیش‌نویس فاکتور همین شرکت ممکن است.")
        invoice = existing
        for key, value in values.items():
            setattr(invoice, key, value)
        db.execute(delete(InvoiceLine).where(
            InvoiceLine.company_id == company_id, InvoiceLine.invoice_id == invoice.id,
        ))
    else:
        invoice = Invoice(id=operation_id, company_id=company_id, direction=direction, created_by=actor, **values)
        db.add(invoice)
    db.flush()
    db.add_all([
        InvoiceLine(
            company_id=company_id, invoice_id=invoice.id, position=index, title=item.title,
            quantity=item.quantity, price=item.price, discount=item.discount, net=net, account_id=item.account,
        )
        for index, (item, net) in enumerate(zip(items, nets), 1)
    ])
    db.flush()
    return invoice


def issue_invoice(db, company_id, actor, invoice):
    if invoice.journal_id:
        return invoice
    sales = invoice.direction == "sale"
    trade_account = needed_default(db, company_id, "receivables" if sales else "payables")
    debit, credit = (invoice.amount, 0) if sales else (0, invoice.amount)
    rows = [Posting(trade_account, debit, credit, contact=invoice.contact_id)]
    for item in invoice_items(db, company_id, invoice.id):
        if item.net:
            debit, credit = (0, item.net) if sales else (item.net, 0)
            rows.append(Posting(item.account_id, debit, credit, item.title))
    if invoice.tax:
        tax_account = needed_default(db, company_id, "output_tax" if sales else "input_tax")
        debit, credit = (0, invoice.tax) if sales else (invoice.tax, 0)
        rows.append(Posting(tax_account, debit, credit, "مالیات آزمایشی"))
    journal = create_journal(
        db, company_id, actor, invoice.issued_on, f"فاکتور {invoice.number}", rows,
        source=invoice.direction, source_id=invoice.id, post=True,
    )
    invoice.journal_id = journal.id
    return invoice


def total_settled(db, company_id, invoice_id):
    return db.scalar(select(func.coalesce(func.sum(Payment.amount), 0)).where(
        Payment.company_id == company_id, Payment.invoice_id == invoice_id,
    ))


def settle_invoice(db, company_id, actor, invoice, payment_id, method, amount, booked_on, reference):
    prior = db.get(Payment, payment_id)
    if prior:
        if prior.company_id == company_id and prior.invoice_id == invoice.id:
            return prior
        raise FinanceError("شناسهٔ دریافت یا پرداخت معتبر نیست.")
    if not invoice.journal_id or booked_on < invoice.issued_on:
        raise FinanceError("ابتدا فاکتور را قطعی کنید و تاریخ دریافت یا پرداخت را بررسی کنید.")
    if not 0 < amount <= invoice.amount - total_settled(db, company_id, invoice.id):
        raise FinanceError("مبلغ باید مثبت و حداکثر به اندازهٔ ماندهٔ فاکتور باشد.")
    trade = db.scalar(select(JournalLine.account_id).where(
        JournalLine.company_id == company_id, JournalLine.journal_entry_id == invoice.journal_id,
        JournalLine.line_number == 1,
    ))
    if trade is None:
        raise FinanceError("سند مرجع فاکتور ناقص است.")
    treasury = needed_default(db, company_id, method)
    sales = invoice.direction == "sale"
    debit, credit = (amount, 0) if sales else (0, amount)
    source = "receipt" if sales else "payment"
    journal = create_journal(
        db, company_id, actor, booked_on, f"{'دریافت' if sales else 'پرداخت'} بابت {invoice.number}",
        [Posting(treasury, debit, credit), Posting(trade, credit, debit, contact=invoice.contact_id)],
        source=source, source_id=payment_id, post=True,
    )
    payment = Payment(
        id=payment_id, company_id=company_id, invoice_id=invoice.id, journal_id=journal.id,
        account_id=treasury, booked_on=booked_on, amount=amount, reference=reference,
    )
    db.add(payment)
    return payment


def report_balances(db: Session, company_id, start=None, end=None):
    query = select(
        Account.id, Account.code, Account.name, Account.account_type,
        func.sum(JournalLine.debit).label("debit"), func.sum(JournalLine.credit).label("credit"),
    ).select_from(Account).join(JournalLine, (JournalLine.account_id == Account.id) & (JournalLine.company_id == Account.company_id))     .join(JournalEntry, (JournalEntry.id == JournalLine.journal_entry_id) & (JournalEntry.company_id == JournalLine.company_id))     .where(Account.company_id == company_id, JournalEntry.status == "posted")     .group_by(Account.id, Account.code, Account.name, Account.account_type).order_by(Account.code)
    if start:
        query = query.where(JournalEntry.entry_date >= start)
    if end:
        query = query.where(JournalEntry.entry_date <= end)
    return db.execute(query).all()


def open_invoices(db, company_id, direction=None):
    paid = select(
        Payment.invoice_id, func.sum(Payment.amount).label("paid"),
    ).where(Payment.company_id == company_id).group_by(Payment.invoice_id).subquery()
    query = select(Invoice, Contact.name, func.coalesce(paid.c.paid, 0).label("paid")).join(
        Contact, (Contact.id == Invoice.contact_id) & (Contact.company_id == Invoice.company_id),
    ).outerjoin(paid, Invoice.id == paid.c.invoice_id).where(Invoice.company_id == company_id)
    if direction:
        query = query.where(Invoice.direction == direction)
    return db.execute(query.order_by(Invoice.issued_on.desc(), Invoice.number.desc())).all()


def bank_candidates(db, company_id, bank_row):
    if bank_row.line_id:
        return []
    used = select(BankMovement.line_id).where(
        BankMovement.company_id == company_id, BankMovement.line_id.is_not(None),
    )
    return db.execute(select(JournalLine.id, JournalEntry.entry_number).join(
        JournalEntry, (JournalEntry.id == JournalLine.journal_entry_id) &
        (JournalEntry.company_id == JournalLine.company_id),
    ).where(
        JournalLine.company_id == company_id, JournalEntry.status == "posted",
        JournalLine.account_id == bank_row.account_id, JournalEntry.entry_date == bank_row.booked_on,
        JournalLine.debit - JournalLine.credit == bank_row.amount, JournalLine.id.not_in(used),
    ).order_by(JournalEntry.entry_number)).all()
