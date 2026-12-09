"""Ledger controls shared by HTML and JSON interfaces."""

from datetime import datetime, timezone
from sqlalchemy import select, func
from app.models.accounting import (
    Account,
    Contact,
    FiscalPeriod,
    JournalEntry,
    JournalLine,
)
from app.models.identity import Company, CompanyMember, Role
from app.models.ledger_control import Dimension, PeriodSnapshot
from app.services import audit


class LedgerError(ValueError):
    pass


MANAGERS = {"owner", "admin"}
HISTORICAL_SOURCES = {"reversal", "closing", "closing_reversal"}
OPERATIONAL_SOURCES = HISTORICAL_SOURCES | {
    "sale",
    "purchase",
    "receipt",
    "payment",
    "expense",
    "income",
}


def role_for(db, company_id, actor):
    role = db.scalar(
        select(Role.name)
        .join(
            CompanyMember,
            (CompanyMember.role_id == Role.id)
            & (CompanyMember.company_id == Role.company_id),
        )
        .join(Company, Company.id == Role.company_id)
        .where(
            CompanyMember.company_id == company_id,
            CompanyMember.user_id == actor,
            CompanyMember.status == "active",
            Company.is_active.is_(True),
        )
    )
    if role not in {"owner", "admin", "accountant", "viewer"}:
        raise LedgerError("عضویت فعال و نقش معتبر لازم است.")
    db.info["audit_actor"] = actor
    return role


def manager(db, company_id, actor):
    role = role_for(db, company_id, actor)
    if role not in MANAGERS:
        raise LedgerError("تأیید و قطعی‌سازی فقط برای مالک یا مدیر مجاز است.")
    return role


def lock(db, company_id):
    if (
        db.scalar(
            select(Company)
            .where(Company.id == company_id, Company.is_active.is_(True))
            .with_for_update()
        )
        is None
    ):
        raise LedgerError("شرکت فعال پیدا نشد.")


def period_for(db, company_id, day):
    periods = db.scalars(
        select(FiscalPeriod).where(
            FiscalPeriod.company_id == company_id,
            FiscalPeriod.start_date <= day,
            FiscalPeriod.end_date >= day,
        )
    ).all()
    if len(periods) != 1 or periods[0].status != "open":
        raise LedgerError("برای تاریخ سند یک دوره مالی باز لازم است.")
    period = periods[0]
    if period.locked_through and day <= period.locked_through:
        raise LedgerError("تاریخ سند در محدودهٔ قفل‌شدهٔ دوره است.")
    return period


def validate_dimensions(
    db, company_id, postings, *, posting=True, allow_inactive=False
):
    for row in postings:
        account = db.scalar(
            select(Account).where(
                Account.company_id == company_id,
                Account.id == row.account,
                *([Account.is_active.is_(True)] if not allow_inactive else []),
                Account.is_group.is_(False),
            )
        )
        if not account:
            raise LedgerError("حساب فعال و قابل ثبتِ همین شرکت را انتخاب کنید.")
        if row.contact:
            if not db.scalar(
                select(Contact.id).where(
                    Contact.company_id == company_id,
                    Contact.id == row.contact,
                    *([Contact.is_active.is_(True)] if not allow_inactive else []),
                )
            ):
                raise LedgerError("طرف حساب فعالِ همین شرکت لازم است.")
        if posting and account.requires_contact and not row.contact:
            raise LedgerError(f"حساب {account.code} به طرف حساب نیاز دارد.")
        for attr, kind in [
            ("project", "project"),
            ("cost_center", "cost_center"),
            ("contract", "contract"),
        ]:
            value = getattr(row, attr, None)
            if value and not db.scalar(
                select(Dimension.id).where(
                    Dimension.company_id == company_id,
                    Dimension.id == value,
                    Dimension.kind == kind,
                    *([Dimension.is_active.is_(True)] if not allow_inactive else []),
                )
            ):
                raise LedgerError(
                    "بُعد مالی فعال و از نوع صحیح همین شرکت را انتخاب کنید."
                )
            if posting and getattr(account, "requires_" + attr, False) and not value:
                raise LedgerError(
                    f"{dict(project='پروژه', cost_center='مرکز هزینه', contract='قرارداد')[kind]} برای حساب {account.code} الزامی است."
                )


def postings_of(entry):
    from app.services.finance import Posting

    return [
        Posting(
            l.account_id,
            l.debit,
            l.credit,
            l.description or "",
            l.contact_id,
            l.project_id,
            l.cost_center_id,
            l.contract_id,
        )
        for l in entry.lines
    ]


def get_entry(db, company_id, entry_id):
    from sqlalchemy.orm import selectinload

    row = db.scalar(
        select(JournalEntry)
        .options(selectinload(JournalEntry.lines))
        .where(JournalEntry.company_id == company_id, JournalEntry.id == entry_id)
        .with_for_update()
    )
    if not row:
        raise LedgerError("سند در این شرکت پیدا نشد.")
    return row


def version_check(row, version):
    if version is None or row.version != version:
        raise LedgerError(
            "نسخهٔ سند تغییر کرده است؛ صفحه را تازه کنید و دوباره بررسی کنید."
        )


def submit(db, company_id, actor, row):
    role = role_for(db, company_id, actor)
    if role not in {"owner", "admin", "accountant"}:
        raise LedgerError("اجازه ارسال سند ندارید.")
    if row.is_void or row.status not in {"draft", "rejected"}:
        raise LedgerError("فقط پیش‌نویس یا سند برگشت‌داده‌شده قابل ارسال است.")
    from app.services.accounting import validate_entry, AccountingValidationError

    try:
        validate_entry(row)
    except AccountingValidationError as error:
        raise LedgerError(
            "برای ارسال سند، ردیف‌ها باید معتبر و جمع بدهکار و بستانکار برابر باشد."
        ) from error
    period_for(db, company_id, row.entry_date)
    validate_dimensions(db, company_id, postings_of(row))
    row.status = "pending_approval"
    row.submitted_at = datetime.now(timezone.utc)
    row.version += 1
    row.review_note = None
    audit.record(db, company_id, actor, "journal.submit", "journal_entries", row.id)


def review(db, company_id, actor, row, decision, reason):
    role = manager(db, company_id, actor)
    if row.status != "pending_approval":
        raise LedgerError("سند در صف تأیید نیست.")
    if decision not in {"approve", "reject"} or not reason.strip():
        raise LedgerError("تصمیم و دلیل بررسی لازم است.")
    if actor in {row.created_by, row.last_edited_by} and role != "owner":
        raise LedgerError(
            "مدیر نمی‌تواند سند تهیه‌شدهٔ خود را تأیید کند؛ مالک یا مدیر دیگری باید بررسی کند."
        )
    row.status = "approved" if decision == "approve" else "rejected"
    row.approved_by = actor if decision == "approve" else None
    row.review_note = reason.strip()
    row.version += 1
    audit.record(
        db,
        company_id,
        actor,
        "journal." + decision,
        "journal_entries",
        row.id,
        {"reason": reason, "owner_self_review": actor == row.created_by},
    )


def authorize_post(db, company_id, actor, row):
    role = manager(db, company_id, actor)
    if row.is_void:
        raise LedgerError("سند لغوشده قابل قطعی‌سازی نیست.")
    if row.status == "posted":
        return
    if row.status == "draft" and (
        role == "owner" or row.source_type in OPERATIONAL_SOURCES
    ):
        # Owner-managed small companies retain a one-step path, visibly audited.
        direct = row.source_type in {"manual", "opening"}
        row.approved_by = actor
        row.review_note = row.review_note or (
            "تأیید مستقیم مالک" if direct else "تأیید عملیات مالی"
        )
        row.status = "approved"
        audit.record(
            db,
            company_id,
            actor,
            "journal.owner_direct_approval"
            if direct
            else "journal.operational_approval",
            "journal_entries",
            row.id,
            {"reason": row.review_note},
        )
    if row.status != "approved":
        raise LedgerError("ابتدا سند را برای بررسی ارسال و تأیید کنید.")


def reverse(db, company_id, actor, original, day, reason):
    manager(db, company_id, actor)
    lock(db, company_id)
    if original.status != "posted" or original.source_type in {
        "closing",
        "closing_reversal",
    }:
        raise LedgerError(
            "سند قطعی عادی را انتخاب کنید؛ برگشت بستن دوره از بازگشایی دوره انجام می‌شود."
        )
    if original.source_type not in {"manual", "opening"}:
        raise LedgerError(
            "برای حفظ ارتباط فاکتور و تسویه، برگشت عمومی فقط برای سند دستی و افتتاحیه مجاز است."
        )
    if original.reversal_of_id:
        raise LedgerError("سند معکوس را دوباره معکوس نکنید؛ سند اصلاحی مستقل بسازید.")
    if day < original.entry_date or not reason.strip():
        raise LedgerError("تاریخ برگشت نباید قبل از اصل باشد و دلیل لازم است.")
    if db.scalar(
        select(JournalEntry.id).where(
            JournalEntry.company_id == company_id,
            JournalEntry.reversal_of_id == original.id,
        )
    ):
        raise LedgerError("این سند قبلاً معکوس شده است.")
    from app.services import finance
    from app.services.finance import Posting

    rows = [
        Posting(
            l.account_id,
            l.credit,
            l.debit,
            l.description or "",
            l.contact_id,
            l.project_id,
            l.cost_center_id,
            l.contract_id,
        )
        for l in original.lines
    ]
    result = finance.create_journal(
        db,
        company_id,
        actor,
        day,
        f"برگشت سند {original.entry_number}: {reason}",
        rows,
        source="reversal",
        source_id=original.id,
        post=False,
    )
    result.reversal_of_id = original.id
    finance.finalize_journal(db, company_id, actor, result)
    audit.record(
        db,
        company_id,
        actor,
        "journal.reverse",
        "journal_entries",
        original.id,
        {"reversal_id": str(result.id), "reason": reason},
    )
    return result


def set_period(db, company_id, actor, period, action, reason, locked_through=None):
    manager(db, company_id, actor)
    lock(db, company_id)
    period = db.scalar(
        select(FiscalPeriod)
        .where(FiscalPeriod.company_id == company_id, FiscalPeriod.id == period.id)
        .with_for_update()
    )
    if period is None:
        raise LedgerError("دوره مالی در این شرکت پیدا نشد.")
    if not reason.strip():
        raise LedgerError("دلیل عملیات دوره لازم است.")
    db.info["audit_reason"] = reason
    if action == "lock":
        if period.status != "open" or (
            locked_through
            and not period.start_date <= locked_through <= period.end_date
        ):
            raise LedgerError("تاریخ قفل باید داخل دوره باز باشد.")
        period.locked_through = locked_through
    elif action == "close":
        if period.status != "open":
            raise LedgerError("دوره از قبل بسته است.")
        if db.scalar(
            select(FiscalPeriod.id)
            .where(
                FiscalPeriod.company_id == company_id,
                FiscalPeriod.end_date < period.start_date,
                FiscalPeriod.status == "open",
            )
            .limit(1)
        ):
            raise LedgerError("ابتدا دوره‌های باز قبلی را ببندید.")
        outstanding = db.scalar(
            select(func.count(JournalEntry.id)).where(
                JournalEntry.company_id == company_id,
                JournalEntry.fiscal_period_id == period.id,
                JournalEntry.status.in_(
                    ["draft", "pending_approval", "approved", "rejected"]
                ),
                JournalEntry.is_void.is_(False),
            )
        )
        if outstanding:
            raise LedgerError("پیش از بستن دوره، اسناد غیرقطعی را تعیین تکلیف کنید.")
        # Close temporary account balances into retained earnings; the ledger is continuous.
        from app.services import finance
        from app.services.finance import Posting
        from sqlalchemy import and_

        balances = db.execute(
            select(
                Account.id,
                JournalLine.contact_id,
                JournalLine.project_id,
                JournalLine.cost_center_id,
                JournalLine.contract_id,
                func.sum(JournalLine.debit - JournalLine.credit),
            )
            .join(
                JournalLine,
                and_(
                    Account.id == JournalLine.account_id,
                    Account.company_id == JournalLine.company_id,
                ),
            )
            .join(
                JournalEntry,
                and_(
                    JournalEntry.id == JournalLine.journal_entry_id,
                    JournalEntry.company_id == JournalLine.company_id,
                ),
            )
            .where(
                Account.company_id == company_id,
                JournalEntry.status == "posted",
                JournalEntry.entry_date <= period.end_date,
                Account.account_type.in_(["revenue", "expense"]),
            )
            .group_by(
                Account.id,
                JournalLine.contact_id,
                JournalLine.project_id,
                JournalLine.cost_center_id,
                JournalLine.contract_id,
            )
        ).all()
        rows = [
            Posting(
                aid,
                debit=-int(amount) if amount < 0 else 0,
                credit=int(amount) if amount > 0 else 0,
                contact=contact,
                project=project,
                cost_center=cost,
                contract=contract,
            )
            for aid, contact, project, cost, contract, amount in balances
            if amount
        ]
        if rows:
            retained = finance.needed_default(db, company_id, "retained_earnings")
            net = sum(r.credit - r.debit for r in rows)
            if net:
                rows.append(
                    Posting(
                        retained,
                        debit=net if net > 0 else 0,
                        credit=-net if net < 0 else 0,
                    )
                )
            if len(rows) >= 2:
                previous_lock = period.locked_through
                period.locked_through = None
                db.flush()
                entry = finance.create_journal(
                    db,
                    company_id,
                    actor,
                    period.end_date,
                    "بستن حساب‌های موقت: " + period.name,
                    rows,
                    source="closing",
                    source_id=period.id,
                    post=True,
                )
                period.locked_through = previous_lock
        period.status = "closed"
        period.closed_at = datetime.now(timezone.utc)
        period.closed_by = actor
    elif action == "reopen":
        if role_for(db, company_id, actor) != "owner":
            raise LedgerError("بازگشایی دوره فقط برای مالک مجاز است.")
        if period.status != "closed":
            raise LedgerError("دوره بسته نیست.")
        later = db.scalar(
            select(FiscalPeriod.id)
            .where(
                FiscalPeriod.company_id == company_id,
                FiscalPeriod.start_date > period.end_date,
                FiscalPeriod.status == "closed",
            )
            .limit(1)
        )
        if later:
            raise LedgerError("ابتدا دوره‌های بستهٔ بعدی را بازگشایی کنید.")
        # Existing period snapshots become stale; they may not silently survive a reopen.
        if db.scalar(
            select(PeriodSnapshot.period_id)
            .where(
                PeriodSnapshot.company_id == company_id,
                PeriodSnapshot.source_period_id == period.id,
            )
            .limit(1)
        ):
            raise LedgerError(
                "این دوره مبنای افتتاحیهٔ بعدی است؛ ابتدا افتتاحیهٔ بعدی را با دلیل باطل کنید."
            )
        period.status = "open"
        period.locked_through = None
        db.flush()
        from app.services import finance
        from app.services.finance import Posting

        closings = db.scalars(
            select(JournalEntry).where(
                JournalEntry.company_id == company_id,
                JournalEntry.fiscal_period_id == period.id,
                JournalEntry.source_type == "closing",
            )
        ).all()
        for old in closings:
            if db.scalar(
                select(JournalEntry.id).where(
                    JournalEntry.company_id == company_id,
                    JournalEntry.reversal_of_id == old.id,
                )
            ):
                continue
            row = finance.create_journal(
                db,
                company_id,
                actor,
                period.end_date,
                "بازگشایی: " + reason,
                [
                    Posting(
                        l.account_id,
                        l.credit,
                        l.debit,
                        l.description or "",
                        l.contact_id,
                        l.project_id,
                        l.cost_center_id,
                        l.contract_id,
                    )
                    for l in old.lines
                ],
                source="closing_reversal",
                post=False,
            )
            row.reversal_of_id = old.id
            finance.finalize_journal(db, company_id, actor, row)
        period.closed_at = None
        period.closed_by = None
    else:
        raise LedgerError("عملیات دوره معتبر نیست.")
    audit.record(
        db,
        company_id,
        actor,
        "period." + action,
        "fiscal_periods",
        period.id,
        {
            "reason": reason,
            "locked_through": str(locked_through) if locked_through else None,
        },
    )


def rollover(db, company_id, actor, period, target):
    manager(db, company_id, actor)
    lock(db, company_id)
    if (
        period.status != "closed"
        or target.status != "open"
        or target.start_date <= period.end_date
    ):
        raise LedgerError("مبدأ باید بسته و مقصد باید دوره بازِ بعدی باشد.")
    if db.scalar(
        select(FiscalPeriod.id).where(
            FiscalPeriod.company_id == company_id,
            FiscalPeriod.start_date > period.end_date,
            FiscalPeriod.start_date < target.start_date,
        )
    ):
        raise LedgerError("انتقال باید به دورهٔ بلافاصله بعد انجام شود.")
    if db.get(PeriodSnapshot, (company_id, target.id)):
        raise LedgerError("افتتاحیهٔ این دوره قبلاً ثبت شده است.")
    from app.services.finance import report_balances

    balances = report_balances(db, company_id, end=period.end_date)
    rows = [
        {
            "account_id": str(r.id),
            "code": r.code,
            "name": r.name,
            "type": r.account_type,
            "debit": max(0, int(r.debit - r.credit)),
            "credit": max(0, int(r.credit - r.debit)),
        }
        for r in balances
        if r.account_type not in {"revenue", "expense"}
    ]
    db.add(
        PeriodSnapshot(
            company_id=company_id,
            period_id=target.id,
            source_period_id=period.id,
            created_by=actor,
            balances=rows,
        )
    )
    audit.record(
        db,
        company_id,
        actor,
        "period.rollover",
        "fiscal_periods",
        target.id,
        {
            "source_period": str(period.id),
            "basis": "continuous_ledger_snapshot_no_duplicate_posting",
        },
    )
    return rows
