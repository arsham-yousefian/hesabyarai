from collections import defaultdict
from datetime import date

from fastapi import APIRouter, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload

from app.models.accounting import Account, JournalEntry, JournalLine
from app.services import ai_workspace
from app.models.ai_workspace import AIConversation
from fastapi import HTTPException
from app.services import finance
from app.web import demo
from app.web.common import Db, Form, search_text, uuid_or_none, redirect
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
    ("trial", "تراز آزمایشی"),
    ("ledger", "دفتر کل"),
    ("income", "سود و زیان"),
    ("balance", "ترازنامه"),
    ("cash", "جریان نقد"),
    ("parties", "مانده طرف‌حساب‌ها"),
)
ENTRY_LINK = "/accounting/"


def profit(balances):
    revenue = sum(
        row.credit - row.debit for row in balances if row.account_type == "revenue"
    )
    expense = sum(
        row.debit - row.credit for row in balances if row.account_type == "expense"
    )
    return revenue, expense


def portfolio(ctx):
    invoices = finance.open_invoices(ctx.db, ctx.id)
    return {
        label: sum(
            row[0].amount - row.paid
            for row in invoices
            if row[0].direction == label and row[0].journal_id
        )
        for label in ("sale", "purchase")
    }


@router.get("/dashboard")
def dashboard(request: Request, db: Db):
    if not (ctx := resolve_workspace(request, db)):
        return redirect("/login?next=" + request.url.path)
    balances = finance.report_balances(db, ctx.id)
    revenue, expense = profit(finance.report_balances(db, ctx.id, performance=True))
    open_amounts = portfolio(ctx)
    default_ids = finance.defaults_for(db, ctx.id)
    treasury_ids = finance.treasury_ids(db, ctx.id)
    cash = sum(row.debit - row.credit for row in balances if row.id in treasury_ids)
    period = period_from(request)
    trend, has_trend = company_trend(ctx, int(period), date.today())
    counts = dict(
        db.execute(
            select(JournalEntry.status, func.count())
            .where(
                JournalEntry.company_id == ctx.id,
                JournalEntry.is_void.is_(False),
            )
            .group_by(JournalEntry.status)
        ).all()
    )
    void_count = (
        db.scalar(
            select(func.count())
            .select_from(JournalEntry)
            .where(JournalEntry.company_id == ctx.id, JournalEntry.is_void.is_(True))
        )
        or 0
    )
    if void_count:
        counts["void"] = void_count
    kind = request.query_params.get("kind", "")
    query = request.query_params.get("q", "")[:200].strip()
    incoming, outgoing = (
        ("receipt", "income", "sale"),
        ("payment", "expense", "purchase"),
    )
    statement = select(JournalEntry).where(JournalEntry.company_id == ctx.id)
    if kind in ("income", "expense"):
        statement = statement.where(
            JournalEntry.source_type.in_(incoming if kind == "income" else outgoing)
        )
    if query:
        parts = search_text(query)
        conditions = [JournalEntry.description.icontains(query, autoescape=True)]
        if parts.isascii() and parts.isdigit() and len(parts) < 19:
            conditions.append(JournalEntry.entry_number == int(parts))
        statement = statement.where(or_(*conditions))
    entries = db.scalars(
        statement.options(selectinload(JournalEntry.lines))
        .order_by(JournalEntry.entry_number.desc())
        .limit(8)
    ).all()
    rows = [
        {
            "title": entry.description,
            "initials": initials(entry.description),
            "id": entry.entry_number,
            "date": entry.entry_date,
            "amount": ctx.money(sum(line.debit for line in entry.lines)),
            "type": "income"
            if entry.source_type in incoming
            else "expense"
            if entry.source_type in outgoing
            else "neutral",
            "status": "لغوشده"
            if entry.is_void
            else {
                "posted": "قطعی",
                "draft": "پیش‌نویس",
                "pending_approval": "در انتظار تأیید",
                "approved": "تأییدشده",
                "rejected": "ردشده",
                "reversed": "برگشتی",
            }.get(entry.status, entry.status),
            "status_tone": "green" if entry.status == "posted" else "peach",
            "detail": ENTRY_LINK + str(entry.id),
        }
        for entry in entries
    ]
    metrics = (
        ("درآمد کل", ctx.money(revenue), ctx.unit, "arrow-down-left", "green"),
        ("هزینه کل", ctx.money(expense), ctx.unit, "arrow-up-left", "peach"),
        ("سود خالص", ctx.money(revenue - expense), ctx.unit, "wallet", "blue"),
        ("ماندهٔ نقد و بانک", ctx.money(cash), ctx.unit, "credit-card", "violet"),
    )
    return ctx.show(
        request,
        "dashboard.html",
        "داشبورد مالی",
        metrics=metrics,
        periods=PERIODS,
        period=period,
        chart=trend_geometry(trend, has_records=has_trend),
        chart_unit=ctx.unit,
        docs=status_panel(counts),
        rows=rows,
        kind=kind,
        outstanding=(
            ctx.money(open_amounts["sale"]),
            ctx.money(open_amounts["purchase"]),
        ),
    )


def ledger_rows(ctx, start, end, account_id):
    query = (
        select(JournalEntry, JournalLine, Account)
        .select_from(JournalEntry)
        .join(
            JournalLine,
            (JournalLine.company_id == JournalEntry.company_id)
            & (JournalLine.journal_entry_id == JournalEntry.id),
        )
        .join(
            Account,
            (Account.id == JournalLine.account_id)
            & (Account.company_id == JournalLine.company_id),
        )
        .where(
            JournalEntry.company_id == ctx.id,
            JournalEntry.status == "posted",
        )
    )
    if account_id:
        query = query.where(Account.id == account_id)
    if start:
        query = query.where(JournalEntry.entry_date >= start)
    if end:
        query = query.where(JournalEntry.entry_date <= end)
    items = ctx.db.execute(
        query.order_by(
            JournalEntry.entry_date.desc(),
            JournalEntry.entry_number.desc(),
            JournalLine.line_number,
        )
    ).all()
    return [
        (
            [
                entry.entry_date,
                entry.entry_number,
                account.code + " · " + account.name,
                row.description or entry.description,
                ctx.money(row.debit),
                ctx.money(row.credit),
            ],
            ENTRY_LINK + str(entry.id),
        )
        for entry, row, account in items
    ]


def reporting(ctx, requested, start, end, account_id):
    balances = finance.report_balances(
        ctx.db, ctx.id, None if requested == "balance" else start, end
    )
    if requested == "ledger":
        return (
            ("تاریخ", "سند", "حساب", "شرح", "بدهکار", "بستانکار"),
            ledger_rows(ctx, start, end, account_id),
            [],
        )
    if requested == "parties":
        totals = defaultdict(int)
        for invoice, name, paid in finance.open_invoices(ctx.db, ctx.id, as_of=end):
            if invoice.journal_id:
                totals[(name, invoice.direction)] += invoice.amount - paid
        return (
            ("طرف حساب", "نوع مانده", "مانده"),
            [
                (
                    [
                        name,
                        "دریافتنی" if direction == "sale" else "پرداختنی",
                        ctx.money(net),
                    ],
                    None,
                )
                for (name, direction), net in totals.items()
                if net
            ],
            [],
        )
    if requested == "income":
        balances = finance.report_balances(ctx.db, ctx.id, start, end, performance=True)
        revenue, expense = profit(
            finance.report_balances(ctx.db, ctx.id, start, end, performance=True)
        )
        return (
            ("حساب", "مانده"),
            [
                (
                    [
                        row.name,
                        ctx.money(
                            row.credit - row.debit
                            if row.account_type == "revenue"
                            else row.debit - row.credit
                        ),
                    ],
                    None,
                )
                for row in balances
                if row.account_type in ("revenue", "expense")
            ],
            [("درآمد", revenue), ("هزینه", expense), ("سود", revenue - expense)],
        )
    if requested == "balance":
        revenue, expense = profit(balances)
        metrics = [
            (
                "دارایی",
                sum(
                    row.debit - row.credit
                    for row in balances
                    if row.account_type == "asset"
                ),
            ),
            (
                "بدهی",
                sum(
                    row.credit - row.debit
                    for row in balances
                    if row.account_type == "liability"
                ),
            ),
            (
                "حقوق مالکانه با سود انباشته",
                revenue
                - expense
                + sum(
                    row.credit - row.debit
                    for row in balances
                    if row.account_type == "equity"
                ),
            ),
        ]
        return (
            ("حساب", "مانده"),
            [
                (
                    [
                        row.name,
                        ctx.money(
                            row.debit - row.credit
                            if row.account_type == "asset"
                            else row.credit - row.debit
                        ),
                    ],
                    None,
                )
                for row in balances
                if row.account_type in ("asset", "liability", "equity")
            ],
            metrics,
        )
    if requested == "cash":
        flows = finance.cash_movements(ctx.db, ctx.id, start, end)
        return (
            ("عنوان", "مبلغ"),
            [
                ([label, ctx.money(flows[key])], None)
                for key, label in (
                    ("cash_in", "ورود خالص نقد در سطح سند"),
                    ("cash_out", "خروج خالص نقد در سطح سند"),
                    ("net_change", "تغییر خالص نقد"),
                    ("internal_transfers", "گردش نقد داخلی/تهاترشده درون سند"),
                )
            ],
            [],
        )
    return (
        (
            "کد",
            "حساب",
            "گردش بدهکار",
            "گردش بستانکار",
            "مانده بدهکار",
            "مانده بستانکار",
        ),
        [
            (
                [
                    row.code,
                    row.name,
                    ctx.money(row.debit),
                    ctx.money(row.credit),
                    ctx.money(max(0, row.debit - row.credit)),
                    ctx.money(max(0, row.credit - row.debit)),
                ],
                None,
            )
            for row in balances
        ],
        [
            ("جمع بدهکار", sum(row.debit for row in balances)),
            ("جمع بستانکار", sum(row.credit for row in balances)),
        ],
    )


@router.get("/reports")
def reports(request: Request, db: Db):
    if not (ctx := resolve_workspace(request, db)):
        return redirect("/login?next=" + request.url.path)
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
    headers, rows, totals = (
        ([], [], [])
        if error
        else reporting(
            ctx,
            view,
            start,
            end,
            uuid_or_none(request.query_params.get("account")),
        )
    )
    return ctx.show(
        request,
        "finance_report.html",
        "گزارش‌های مالی",
        reports=REPORTS,
        view=view,
        headers=headers,
        rows=rows,
        totals=totals,
        accounts=ctx.accounts(),
        error=error,
        status_code=422 if error else 200,
    )


def assistant_conversation(ctx, request):
    requested = uuid_or_none(request.query_params.get("conversation"))
    if requested:
        return ai_workspace.conversation(ctx.db, ctx.id, requested)
    return ctx.db.scalar(
        select(AIConversation)
        .where(
            AIConversation.company_id == ctx.id,
            AIConversation.created_by == ctx.user.id,
        )
        .order_by(AIConversation.updated_at.desc())
        .limit(1)
    )


def show_assistant(ctx, request, *, error=None, tool_result=None):
    from app.api.routes import ai

    conv = assistant_conversation(ctx, request)
    history = ai_workspace.message_rows(ctx.db, ctx.id, conv.id) if conv else []
    detail = (
        ai.conversation_detail(ctx.id, conv.id, ctx.db, ctx.user)
        if conv
        else {"proposals": []}
    )
    accounts = ctx.accounts()
    account_names = {str(item.id): f"{item.code} · {item.name}" for item in ctx.db.scalars(
        select(Account).where(Account.company_id == ctx.id)
    )}
    return ctx.show(
        request,
        "finance_assistant.html",
        "دستیار مالی",
        question=request.query_params.get("prompt", "")[:1200],
        history=history,
        conversation=conv,
        conversations=ai.list_conversations(ctx.id, ctx.db, ctx.user),
        proposals=detail["proposals"],
        accounts=accounts,
        account_names=account_names,
        health=ai.ai_health(),
        tool_result=tool_result,
        error=error,
        status_code=422 if error else 200,
    )


@router.get("/assistant")
def assistant_page(request: Request, db: Db):
    if not (ctx := resolve_workspace(request, db)):
        return redirect("/login?next=" + request.url.path)
    return show_assistant(ctx, request)


@router.post("/assistant")
def assistant_answer(request: Request, db: Db, form: Form):
    if not (ctx := resolve_workspace(request, db)):
        return redirect("/login?next=/assistant")
    question = demo.form_value(form, "prompt", 1200).strip()
    if not question:
        raise HTTPException(422, "پرسش نمی‌تواند خالی باشد.")
    conv = assistant_conversation(ctx, request)
    if conv is None:
        conv = AIConversation(
            company_id=ctx.id, created_by=ctx.user.id, title="گفت‌وگوی جدید"
        )
        db.add(conv)
        db.flush()
    conv = ai_workspace.conversation(db, ctx.id, conv.id, lock=True)
    ai_workspace.respond(db, ctx.id, conv, question)
    db.commit()
    from app.web.common import redirect

    return redirect(f"/assistant?conversation={conv.id}")


@router.post("/assistant/{action}")
def assistant_action(action: str, request: Request, db: Db, form: Form):
    from pydantic import ValidationError
    from app.api.routes import ai
    from app.web.common import redirect

    if not (ctx := resolve_workspace(request, db)):
        raise HTTPException(401, "ابتدا وارد شرکت شوید.")
    try:
        if action == "new":
            row = ai.create_conversation(ctx.id, ai.ConversationIn(), db, ctx.user)
            return redirect(f"/assistant?conversation={row['id']}")
        if action == "tool":
            result = ai.run_tool(
                ctx.id,
                ai.ToolIn(
                    tool=form.get("tool"), arguments={"name": form.get("name", "")}
                ),
                db,
                ctx.user,
            )
            return show_assistant(
                ctx,
                request,
                tool_result=result,
            )
        conv = assistant_conversation(ctx, request)
        if conv is None:
            raise HTTPException(422, "ابتدا یک گفت‌وگو ایجاد کنید.")
        if action == "proposal":
            columns = [form.getlist(name) for name in ("account", "debit", "credit", "line_description")]
            if len(set(map(len, columns))) != 1 or len(columns[0]) > 200:
                raise ValueError("ساختار ردیف‌ها معتبر نیست.")
            lines = [
                {"account_id": account, "debit": ctx.read_money(debit), "credit": ctx.read_money(credit),
                 "description": str(description)[:200] or None}
                for account, debit, credit, description in zip(*columns)
                if account or debit or credit or description
            ]
            payload = ai.ProposalIn(
                operation_type="journal_draft",
                title="پیش‌نویس سند حسابداری",
                payload={"entry_date": day(form.get("entry_date")), "description": str(form.get("description", ""))[:400], "lines": lines},
            )
            ai.create_proposal(ctx.id, conv.id, payload, db, ctx.user)
        elif action == "review":
            proposal_id = uuid_or_none(form.get("proposal_id"))
            if proposal_id is None:
                raise HTTPException(422, "شناسه پیشنهاد معتبر نیست.")
            ai.review_proposal(
                ctx.id,
                proposal_id,
                ai.ReviewIn(
                    decision=form.get("decision"), payload_hash=form.get("payload_hash")
                ),
                db,
                ctx.user,
            )
        else:
            raise HTTPException(404, "عملیات پیدا نشد.")
        return redirect(f"/assistant?conversation={conv.id}")
    except (ValidationError, ValueError):
        db.rollback()
        return show_assistant(
            ctx,
            request,
            error="ساختار ورودی معتبر نیست؛ تاریخ، حساب‌ها و تراز مبلغ‌ها را بررسی کنید.",
        )
    except HTTPException as exc:
        db.rollback()
        return show_assistant(ctx, request, error=str(exc.detail))
