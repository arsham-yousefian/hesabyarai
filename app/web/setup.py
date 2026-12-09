from fastapi import APIRouter, Request
from sqlalchemy import select

from app.models.accounting import Account, FiscalPeriod, JournalEntry
from app.services.chart_template import DEFAULT_ACCOUNTS
from app.services.finance import defaults_for
from app.web.common import Db, current_user, redirect, render
from app.web.finance_context import resolve_workspace

router = APIRouter(include_in_schema=False)


@router.get("/setup")
def setup(request: Request, db: Db):
    user = current_user(request, db)
    if not user:
        return redirect("/login?next=/setup")
    ctx = resolve_workspace(request, db)
    if not ctx:
        return render(
            request,
            "setup.html",
            "آماده‌سازی پرونده",
            user=user,
            steps=[
                (
                    "ساخت پرونده و انتخاب واحد پول",
                    False,
                    "/accounting/chart",
                    "ایجاد شرکت",
                )
            ],
        )
    period = db.scalar(
        select(FiscalPeriod.id)
        .where(FiscalPeriod.company_id == ctx.id, FiscalPeriod.status == "open")
        .limit(1)
    )
    chart = db.scalar(
        select(Account.id)
        .where(
            Account.company_id == ctx.id,
            Account.is_active.is_(True),
            Account.is_group.is_(False),
        )
        .limit(1)
    )
    opening = db.scalar(
        select(JournalEntry.status)
        .where(
            JournalEntry.company_id == ctx.id,
            JournalEntry.source_type == "opening",
            JournalEntry.is_void.is_(False),
        )
        .limit(1)
    )
    defaults = defaults_for(db, ctx.id)
    steps = [
        ("پرونده و واحد پول " + ctx.unit, True, "/accounting/chart", "انتخاب پرونده"),
        ("تعریف دوره مالی باز", bool(period), "/settings", "دوره‌های مالی"),
        ("کدینگ حساب‌ها", bool(chart), "/accounting/chart", "کدینگ"),
        (
            "تعیین حساب‌های پیش‌فرض",
            all(key in defaults for key in DEFAULT_ACCOUNTS),
            "/accounting/chart?tab=defaults",
            "حساب‌های پیش‌فرض",
        ),
        (
            "افتتاحیه برای پرونده دارای ماندهٔ قبلی",
            opening == "posted",
            "/accounting/new?opening=1",
            "افتتاحیه",
        ),
    ]
    return ctx.show(request, "setup.html", "آماده‌سازی پرونده", steps=steps)
