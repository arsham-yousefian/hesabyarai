"""Professional ledger controls, backed by the same services as the JSON API."""

import csv
from io import StringIO
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from pydantic import ValidationError
from app.models.accounting import (
    Account,
    Contact,
    FiscalPeriod,
    JournalEntry,
    JournalLine,
)
from app.models.identity import User
from app.models.ledger_control import Dimension, AuditEvent, PeriodSnapshot
from app.services import ledger
from app.web.common import Db, Form, redirect, uuid_or_none
from app.web.finance_context import resolve_workspace, day

router = APIRouter(include_in_schema=False)
KINDS = {"project": "پروژه", "cost_center": "مرکز هزینه", "contract": "قرارداد"}
STATES = {
    "draft": "پیش‌نویس",
    "pending_approval": "در انتظار بررسی",
    "approved": "آماده ثبت قطعی",
    "rejected": "نیازمند اصلاح",
    "posted": "قطعی",
}
TABS = (
    ("queue", "کارتابل اسناد"),
    ("periods", "دوره و پایان سال"),
    ("dimensions", "تفصیلی و ابعاد مالی"),
    ("analysis", "دفتر تفصیلی"),
    ("rules", "قواعد حساب‌ها"),
    ("audit", "ردپای تغییرات"),
)


def analysis_rows(ctx, query):
    clauses = [JournalEntry.company_id == ctx.id, JournalEntry.status == "posted"]
    for name, field in [
        ("account", JournalLine.account_id),
        ("contact", JournalLine.contact_id),
        ("project", JournalLine.project_id),
        ("cost_center", JournalLine.cost_center_id),
        ("contract", JournalLine.contract_id),
    ]:
        value = query.get(name)
        if value:
            ident = uuid_or_none(value)
            if ident is None:
                raise HTTPException(422, "فیلتر دفتر معتبر نیست.")
            clauses.append(field == ident)
    if query.get("end"):
        clauses.append(JournalEntry.entry_date <= day(query.get("end")))
    if (
        query.get("start")
        and query.get("end")
        and day(query["start"]) > day(query["end"])
    ):
        raise HTTPException(422, "ابتدای بازه باید قبل از انتهای آن باشد.")
    rows = ctx.db.execute(
        select(JournalEntry, JournalLine, Account)
        .select_from(JournalEntry)
        .join(
            JournalLine,
            (JournalLine.company_id == JournalEntry.company_id)
            & (JournalLine.journal_entry_id == JournalEntry.id),
        )
        .join(
            Account,
            (Account.company_id == JournalLine.company_id)
            & (Account.id == JournalLine.account_id),
        )
        .where(*clauses)
        .order_by(
            JournalEntry.entry_date, JournalEntry.entry_number, JournalLine.line_number
        )
    ).all()
    start = day(query["start"]) if query.get("start") else None
    opening = sum(
        l.debit - l.credit for e, l, a in rows if start and e.entry_date < start
    )
    selected = [(e, l, a) for e, l, a in rows if not start or e.entry_date >= start]
    result = []
    balance = opening
    names = {
        r.id: r.name
        for r in ctx.db.scalars(select(Dimension).where(Dimension.company_id == ctx.id))
    }
    contacts = {
        r.id: r.name
        for r in ctx.db.scalars(select(Contact).where(Contact.company_id == ctx.id))
    }
    for e, l, a in selected:
        balance += l.debit - l.credit
        result.append(
            {
                "id": e.id,
                "number": e.entry_number,
                "date": e.entry_date,
                "account": a.code + " · " + a.name,
                "description": l.description or e.description,
                "contact": contacts.get(l.contact_id, "—"),
                "project": names.get(l.project_id, "—"),
                "cost_center": names.get(l.cost_center_id, "—"),
                "contract": names.get(l.contract_id, "—"),
                "debit": l.debit,
                "credit": l.credit,
                "balance": balance,
            }
        )
    return result, opening, balance


def show(ctx, request, error=None):
    tab = request.query_params.get("tab", "queue")
    if tab not in dict(TABS):
        tab = "queue"
    db = ctx.db
    entries = (
        db.scalars(
            select(JournalEntry)
            .where(
                JournalEntry.company_id == ctx.id,
                JournalEntry.is_void.is_(False),
                JournalEntry.status != "posted",
            )
            .order_by(JournalEntry.entry_number.desc())
            .limit(200)
        ).all()
        if tab == "queue"
        else []
    )
    periods = (
        db.scalars(
            select(FiscalPeriod)
            .where(FiscalPeriod.company_id == ctx.id)
            .order_by(FiscalPeriod.start_date)
        ).all()
        if tab == "periods"
        else []
    )
    dimensions = db.scalars(
        select(Dimension)
        .where(Dimension.company_id == ctx.id)
        .order_by(Dimension.kind, Dimension.code)
    ).all()
    snapshots = (
        {
            r.period_id: r
            for r in db.scalars(
                select(PeriodSnapshot).where(PeriodSnapshot.company_id == ctx.id)
            )
        }
        if tab == "periods"
        else {}
    )
    users = (
        {
            r.id: r.full_name
            for r in db.scalars(
                select(User)
                .join(AuditEvent, AuditEvent.actor_id == User.id)
                .where(AuditEvent.company_id == ctx.id)
                .distinct()
            )
        }
        if tab == "audit" and ctx.can_post
        else {}
    )
    events = (
        db.scalars(
            select(AuditEvent)
            .where(AuditEvent.company_id == ctx.id)
            .order_by(AuditEvent.created_at.desc(), AuditEvent.id)
            .limit(100)
        ).all()
        if tab == "audit" and ctx.can_post
        else []
    )
    rows, opening, ending = (
        analysis_rows(ctx, request.query_params) if tab == "analysis" else ([], 0, 0)
    )
    if tab == "analysis" and request.query_params.get("download") == "csv":
        stream = StringIO()
        writer = csv.writer(stream)
        writer.writerow(
            [
                "شماره",
                "تاریخ",
                "حساب",
                "شرح",
                "طرف حساب",
                "پروژه",
                "مرکز هزینه",
                "قرارداد",
                "بدهکار",
                "بستانکار",
                "مانده",
            ]
        )
        for row in rows:
            values = [
                row[k]
                for k in (
                    "number",
                    "date",
                    "account",
                    "description",
                    "contact",
                    "project",
                    "cost_center",
                    "contract",
                    "debit",
                    "credit",
                    "balance",
                )
            ]
            writer.writerow(
                [
                    "'" + str(v)
                    if isinstance(v, str)
                    and v.startswith(("=", "+", "-", "@", "\t", "\r"))
                    else v
                    for v in values
                ]
            )
        return Response(
            "\ufeff" + stream.getvalue(),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="detail-ledger.csv"'},
        )
    return ctx.show(
        request,
        "ledger_control.html",
        "کنترل حسابداری",
        tab=tab,
        tabs=TABS,
        entries=entries,
        periods=periods,
        dimensions=dimensions,
        kinds=KINDS,
        states=STATES,
        accounts=ctx.accounts(),
        all_contacts=db.scalars(
            select(Contact).where(Contact.company_id == ctx.id).order_by(Contact.name)
        ).all(),
        snapshots=snapshots,
        events=events,
        users=users,
        analysis=rows,
        opening=opening,
        ending=ending,
        error=error,
        status_code=422 if error else 200,
    )


@router.get("/ledger-control")
def controls(request: Request, db: Db):
    ctx = resolve_workspace(request, db)
    if not ctx:
        return redirect("/login?next=/ledger-control")
    try:
        return show(ctx, request)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@router.post("/ledger-control")
def change(request: Request, db: Db, form: Form):
    ctx = resolve_workspace(request, db)
    if not ctx:
        raise HTTPException(401, "ابتدا وارد شرکت شوید.")
    ctx.lock_for_write(post=True)
    action = str(form.get("action", ""))
    try:
        if action in {"lock", "close", "reopen", "rollover", "invalidate"}:
            period = db.scalar(
                select(FiscalPeriod).where(
                    FiscalPeriod.company_id == ctx.id,
                    FiscalPeriod.id == uuid_or_none(form.get("period")),
                )
            )
            if not period:
                raise ledger.LedgerError("دوره مالی را انتخاب کنید.")
            reason = str(form.get("reason", "")).strip()
            if action == "rollover":
                target = db.scalar(
                    select(FiscalPeriod).where(
                        FiscalPeriod.company_id == ctx.id,
                        FiscalPeriod.id == uuid_or_none(form.get("target")),
                    )
                )
                if not target:
                    raise ledger.LedgerError("دوره مقصد را انتخاب کنید.")
                ledger.rollover(db, ctx.id, ctx.user.id, period, target)
            elif action == "invalidate":
                if len(reason) < 3:
                    raise ledger.LedgerError("دلیل ابطال لازم است.")
                row = db.get(PeriodSnapshot, (ctx.id, period.id))
                if not row:
                    raise ledger.LedgerError("افتتاحیه برای این دوره وجود ندارد.")
                db.info["audit_reason"] = reason
                db.delete(row)
            else:
                ledger.set_period(
                    db,
                    ctx.id,
                    ctx.user.id,
                    period,
                    action,
                    reason,
                    day(form["cutoff"]) if form.get("cutoff") else None,
                )
        elif action == "dimension":
            from app.api.routes.ledger import DimensionIn

            payload = DimensionIn(
                kind=form.get("kind"), code=form.get("code"), name=form.get("name")
            )
            db.add(Dimension(company_id=ctx.id, **payload.model_dump()))
        elif action == "dimension_status":
            row = db.scalar(
                select(Dimension).where(
                    Dimension.company_id == ctx.id,
                    Dimension.id == uuid_or_none(form.get("dimension")),
                )
            )
            if not row:
                raise ledger.LedgerError("بُعد مالی پیدا نشد.")
            row.is_active = not row.is_active
        elif action == "rules":
            row = db.scalar(
                select(Account).where(
                    Account.company_id == ctx.id,
                    Account.id == uuid_or_none(form.get("account")),
                )
            )
            if not row or row.is_group:
                raise ledger.LedgerError("حساب قابل ثبت را انتخاب کنید.")
            if form.get("is_cash_equivalent") and row.account_type != "asset":
                raise ledger.LedgerError("حساب نقد باید دارایی باشد.")
            for key in (
                "is_cash_equivalent",
                "requires_contact",
                "requires_project",
                "requires_cost_center",
            ):
                setattr(row, key, form.get(key) == "1")
        else:
            raise ledger.LedgerError("عملیات معتبر نیست.")
        db.commit()
    except (ValueError, ValidationError, IntegrityError) as e:
        db.rollback()
        return show(
            ctx,
            request,
            "کد تکراری است یا اطلاعات با رکورد دیگری تعارض دارد."
            if isinstance(e, IntegrityError)
            else str(e),
        )
    return redirect(
        "/ledger-control?tab=" + request.query_params.get("tab", "queue") + "&saved=1"
    )
