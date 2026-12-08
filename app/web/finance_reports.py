from collections import defaultdict
from datetime import date

from fastapi import APIRouter, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload

from app.models.accounting import Account, JournalEntry, JournalLine
from app.ai.providers import generate_financial_answer
from app.services import finance
from app.web import demo
from app.web.common import Db, Form, search_text, uuid_or_none
from app.web.dashboard_panels import (
    PERIODS,
    company_trend,
    initials,
    period_from,
    status_panel,
    trend_geometry,
)
from app.web.finance_context import day, resolve_workspace

router = APIRouter(include_in_schema=False)
REPORTS = (
    ("trial", "تراز آزمایشی"), ("ledger", "دفتر کل"), ("income", "سود و زیان"),
    ("balance", "ترازنامه"), ("cash", "جریان نقد"), ("parties", "مانده طرف‌حساب‌ها"),
)
ENTRY_LINK = "/accounting/"


def profit(balances):
    revenue = sum(row.credit - row.debit for row in balances if row.account_type == "revenue")
    expense = sum(row.debit - row.credit for row in balances if row.account_type == "expense")
    return revenue, expense


def portfolio(ctx):
    invoices = finance.open_invoices(ctx.db, ctx.id)
    return {
        label: sum(row[0].amount - row.paid for row in invoices if row[0].direction == label and row[0].journal_id)
        for label in ("sale", "purchase")
    }


@router.get("/dashboard")
def dashboard(request: Request, db: Db):
    if not (ctx := resolve_workspace(request, db)):
        return demo.dashboard(request)
    balances = finance.report_balances(db, ctx.id)
    revenue, expense = profit(balances)
    open_amounts = portfolio(ctx)
    default_ids = finance.defaults_for(db, ctx.id)
    treasury_ids = {default_ids.get(kind) for kind in ("bank", "cash")}
    cash = sum(row.debit - row.credit for row in balances if row.id in treasury_ids)
    period = period_from(request)
    trend, has_trend = company_trend(ctx, int(period), date.today())
    counts = dict(db.execute(select(JournalEntry.status, func.count()).where(
        JournalEntry.company_id == ctx.id,
    ).group_by(JournalEntry.status)).all())
    kind = request.query_params.get("kind", "")
    query = request.query_params.get("q", "")[:200].strip()
    incoming, outgoing = ("receipt", "income", "sale"), ("payment", "expense", "purchase")
    statement = select(JournalEntry).where(JournalEntry.company_id == ctx.id)
    if kind in ("income", "expense"):
        statement = statement.where(JournalEntry.source_type.in_(incoming if kind == "income" else outgoing))
    if query:
        parts = search_text(query)
        conditions = [JournalEntry.description.icontains(query, autoescape=True)]
        if parts.isascii() and parts.isdigit() and len(parts) < 19:
            conditions.append(JournalEntry.entry_number == int(parts))
        statement = statement.where(or_(*conditions))
    entries = db.scalars(statement.options(selectinload(JournalEntry.lines))
                         .order_by(JournalEntry.entry_number.desc()).limit(8)).all()
    rows = [{
        "title": entry.description, "initials": initials(entry.description), "id": entry.entry_number,
        "date": entry.entry_date, "amount": ctx.money(sum(line.debit for line in entry.lines)),
        "type": "income" if entry.source_type in incoming else "expense" if entry.source_type in outgoing else "neutral",
        "status": {"posted":"قطعی","draft":"پیش‌نویس","pending_approval":"در انتظار تأیید",
                   "approved":"تأییدشده","rejected":"ردشده","reversed":"برگشتی"}.get(entry.status, entry.status),
        "status_tone": "green" if entry.status == "posted" else "peach",
        "detail": ENTRY_LINK + str(entry.id),
    } for entry in entries]
    metrics = (
        ("درآمد کل", ctx.money(revenue), ctx.unit, "arrow-down-left", "green"),
        ("هزینه کل", ctx.money(expense), ctx.unit, "arrow-up-left", "peach"),
        ("سود خالص", ctx.money(revenue - expense), ctx.unit, "wallet", "blue"),
        ("ماندهٔ نقد و بانک", ctx.money(cash), ctx.unit, "credit-card", "violet"),
    )
    return ctx.show(
        request, "dashboard.html", "داشبورد مالی", metrics=metrics, periods=PERIODS, period=period,
        chart=trend_geometry(trend, has_records=has_trend), chart_unit=ctx.unit,
        docs=status_panel(counts), rows=rows, kind=kind,
        outstanding=(ctx.money(open_amounts["sale"]), ctx.money(open_amounts["purchase"])),
    )


def ledger_rows(ctx, start, end, account_id):
    query = select(JournalEntry, JournalLine, Account).select_from(JournalEntry).join(
        JournalLine, (JournalLine.company_id == JournalEntry.company_id) &
        (JournalLine.journal_entry_id == JournalEntry.id),
    ).join(Account, (Account.id == JournalLine.account_id) & (Account.company_id == JournalLine.company_id)).where(
        JournalEntry.company_id == ctx.id, JournalEntry.status == "posted",
    )
    if account_id:
        query = query.where(Account.id == account_id)
    if start:
        query = query.where(JournalEntry.entry_date >= start)
    if end:
        query = query.where(JournalEntry.entry_date <= end)
    items = ctx.db.execute(query.order_by(JournalEntry.entry_date.desc(), JournalEntry.entry_number.desc(),
                                         JournalLine.line_number)).all()
    return [
        ([entry.entry_date, entry.entry_number, account.code + " · " + account.name,
          row.description or entry.description, ctx.money(row.debit), ctx.money(row.credit)],
         ENTRY_LINK + str(entry.id)) for entry, row, account in items
    ]


def reporting(ctx, requested, start, end, account_id):
    balances = finance.report_balances(ctx.db, ctx.id, None if requested == "balance" else start, end)
    if requested == "ledger":
        return ("تاریخ", "سند", "حساب", "شرح", "بدهکار", "بستانکار"), ledger_rows(ctx, start, end, account_id), []
    if requested == "parties":
        totals = defaultdict(int)
        for invoice, name, paid in finance.open_invoices(ctx.db, ctx.id):
            if invoice.journal_id:
                totals[(name, invoice.direction)] += invoice.amount - paid
        return ("طرف حساب", "نوع مانده", "مانده"), [
            ([name, "دریافتنی" if direction == "sale" else "پرداختنی", ctx.money(net)], None)
            for (name, direction), net in totals.items() if net
        ], []
    if requested == "income":
        revenue, expense = profit(balances)
        return ("حساب", "مانده"), [
            ([row.name, ctx.money(row.credit - row.debit if row.account_type == "revenue" else row.debit - row.credit)], None)
            for row in balances if row.account_type in ("revenue", "expense")
        ], [("درآمد", revenue), ("هزینه", expense), ("سود", revenue - expense)]
    if requested == "balance":
        revenue, expense = profit(balances)
        metrics = [
            ("دارایی", sum(row.debit - row.credit for row in balances if row.account_type == "asset")),
            ("بدهی", sum(row.credit - row.debit for row in balances if row.account_type == "liability")),
            ("حقوق مالکانه با سود انباشته", revenue - expense + sum(
                row.credit - row.debit for row in balances if row.account_type == "equity"
            )),
        ]
        return ("حساب", "مانده"), [
            ([row.name, ctx.money(row.debit - row.credit if row.account_type == "asset" else row.credit - row.debit)], None)
            for row in balances if row.account_type in ("asset", "liability", "equity")
        ], metrics
    if requested == "cash":
        defaults = finance.defaults_for(ctx.db, ctx.id)
        treasury = [row for row in balances if row.id in (defaults.get("bank"), defaults.get("cash"))]
        return ("حساب نقد", "ورودی", "خروجی", "تغییر خالص"), [
            ([row.name, ctx.money(row.debit), ctx.money(row.credit), ctx.money(row.debit - row.credit)], None)
            for row in treasury
        ], []
    return ("کد", "حساب", "گردش بدهکار", "گردش بستانکار", "مانده بدهکار", "مانده بستانکار"), [
        ([row.code, row.name, ctx.money(row.debit), ctx.money(row.credit),
          ctx.money(max(0, row.debit - row.credit)), ctx.money(max(0, row.credit - row.debit))], None)
        for row in balances
    ], [("جمع بدهکار", sum(row.debit for row in balances)), ("جمع بستانکار", sum(row.credit for row in balances))]


@router.get("/reports")
def reports(request: Request, db: Db):
    if not (ctx := resolve_workspace(request, db)):
        return demo.reports(request)
    view = request.query_params.get("report", "trial")
    if view not in dict(REPORTS):
        view = "trial"
    start = end = None
    error = None
    try:
        if request.query_params.get("from"):
            start = day(request.query_params["from"])
        if request.query_params.get("to"):
            end = day(request.query_params["to"])
        if start and end and start > end:
            raise finance.FinanceError("ابتدای بازه باید قبل از انتهای آن باشد.")
    except finance.FinanceError as problem:
        error = str(problem)
    headers, rows, totals = ([], [], []) if error else reporting(
        ctx, view, start, end, uuid_or_none(request.query_params.get("account")),
    )
    return ctx.show(
        request, "finance_report.html", "گزارش‌های مالی", reports=REPORTS, view=view, headers=headers,
        rows=rows, totals=totals, accounts=ctx.accounts(), error=error, status_code=422 if error else 200,
    )


@router.get("/assistant")
def assistant_page(request: Request, db: Db):
    if not (ctx := resolve_workspace(request, db)):
        return demo.assistant(request)
    return ctx.show(request, "finance_assistant.html", "دستیار مالی", question=request.query_params.get("prompt", "")[:600])


@router.post("/assistant")
def assistant_answer(request: Request, db: Db, form: Form):
    if not (ctx := resolve_workspace(request, db)):
        return demo.send_prompt(request, form)
    question = demo.form_value(form, "prompt", 600)
    key = search_text(question)
    report = "income"
    if any(word in key for word in ("طلب", "مطالب", "پرداختنی", "دریافتنی", "بدهی")):
        open_amounts = portfolio(ctx)
        answer = (f"ماندهٔ فاکتورهای فروش {ctx.money(open_amounts['sale'])} {ctx.unit} و "
                  f"ماندهٔ فاکتورهای خرید {ctx.money(open_amounts['purchase'])} {ctx.unit} است.")
        report = "parties"
    elif any(word in key for word in ("نقد", "بانک", "صندوق")):
        ids = finance.defaults_for(db, ctx.id)
        net = sum(row.debit - row.credit for row in finance.report_balances(db, ctx.id)
                  if row.id in (ids.get("cash"), ids.get("bank")))
        answer = f"ماندهٔ حساب‌های پیش‌فرض صندوق و بانک {ctx.money(net)} {ctx.unit} است."
        report = "cash"
    elif any(word in key for word in ("سود", "زیان", "درآمد", "هزینه", "فروش", "خلاصه", "وضعیت")):
        revenue, expense = profit(finance.report_balances(db, ctx.id))
        answer = (f"در اسناد قطعی، درآمد {ctx.money(revenue)} و هزینه {ctx.money(expense)} {ctx.unit} است. "
                  f"خالص درآمد و هزینه {ctx.money(revenue - expense)} {ctx.unit} است.")
    else:
        answer = "می‌توانی دربارهٔ سود و زیان، مطالبات و بدهی، یا موجودی صندوق و بانک بپرسی."
        report = None
    factual_context = answer
    answer, ai_mode = generate_financial_answer(question, factual_context)
    return ctx.show(
        request, "finance_assistant.html", "دستیار مالی",
        question=question, answer=answer, report=report, ai_mode=ai_mode,
    )
