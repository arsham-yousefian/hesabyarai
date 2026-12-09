"""Phase 1/2 lifecycle endpoints used by both frontends."""

from datetime import date
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.api.deps import get_db, get_current_user
from app.api.routes.financial import access, run_finance
from app.models.accounting import JournalEntry, JournalLine, FiscalPeriod, Account
from app.models.ledger_control import Dimension, AuditEvent, PeriodSnapshot
from app.models.identity import User
from app.schemas.financial import JournalLineIn
from app.services import ledger, finance, audit
from app.services.finance import Posting
from app.api.idempotency import financial_mutation

router = APIRouter(
    prefix="/api/v1/companies/{company_id}/ledger",
    tags=["Ledger control"],
    dependencies=[Depends(financial_mutation)],
)


class DraftIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    entry_date: date
    description: str = Field(min_length=1, max_length=2000)
    lines: list[JournalLineIn] = Field(min_length=2, max_length=200)
    version: int | None = None


class DecisionIn(BaseModel):
    version: int = Field(strict=True, ge=1)
    reason: str = Field(default="", max_length=1000)
    decision: str = Field(default="", pattern="^(approve|reject|)$")
    booked_on: date | None = None


class PeriodAction(BaseModel):
    action: str = Field(pattern="^(close|reopen|lock)$")
    reason: str = Field(min_length=3, max_length=1000)
    locked_through: date | None = None


class DimensionIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    kind: str = Field(pattern="^(project|cost_center|contract)$")
    code: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=200)
    is_active: bool = True


class RolloverIn(BaseModel):
    target_period_id: UUID


class AccountRules(BaseModel):
    is_cash_equivalent: bool
    requires_contact: bool = False
    requires_project: bool = False
    requires_cost_center: bool = False


def entry_dict(row):
    return {
        "id": str(row.id),
        "number": row.entry_number,
        "entry_date": row.entry_date.isoformat(),
        "date": row.entry_date.isoformat(),
        "description": row.description,
        "status": row.status,
        "is_void": row.is_void,
        "version": row.version,
        "review_note": row.review_note,
        "created_by": str(row.created_by),
        "last_edited_by": str(row.last_edited_by) if row.last_edited_by else None,
        "approved_by": str(row.approved_by) if row.approved_by else None,
        "source_type": row.source_type,
        "reversal_of_id": str(row.reversal_of_id) if row.reversal_of_id else None,
        "lines": [
            {
                "account_id": str(l.account_id),
                "contact_id": str(l.contact_id) if l.contact_id else None,
                "project_id": str(l.project_id) if l.project_id else None,
                "cost_center_id": str(l.cost_center_id) if l.cost_center_id else None,
                "contract_id": str(l.contract_id) if l.contract_id else None,
                "description": l.description,
                "debit": l.debit,
                "credit": l.credit,
            }
            for l in row.lines
        ],
    }


def posting_rows(payload):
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
        for l in payload.lines
    ]


def mutate(db, company, user, fn, *, manage=False):
    role = access(db, company, user, True)
    if manage and role not in ledger.MANAGERS:
        raise HTTPException(403, "این عملیات فقط برای مدیر یا مالک مجاز است.")

    def action():
        ledger.lock(db, company)
        return fn()

    return run_finance(db, action)


@router.get("/documents/{entry_id}")
def detail(
    company_id: UUID,
    entry_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    access(db, company_id, user)
    try:
        return entry_dict(ledger.get_entry(db, company_id, entry_id))
    except ledger.LedgerError as e:
        raise HTTPException(404, str(e)) from e


@router.post("/documents", status_code=201)
def create_draft(
    company_id: UUID,
    payload: DraftIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return mutate(
        db,
        company_id,
        user,
        lambda: entry_dict(
            finance.create_journal(
                db,
                company_id,
                user.id,
                payload.entry_date,
                payload.description,
                posting_rows(payload),
            )
        ),
    )


@router.put("/documents/{entry_id}")
def edit_draft(
    company_id: UUID,
    entry_id: UUID,
    payload: DraftIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    def action():
        row = ledger.get_entry(db, company_id, entry_id)
        if (
            row.is_void
            or row.status not in {"draft", "rejected"}
            or row.source_type not in {"manual", "opening"}
        ):
            raise ledger.LedgerError("فقط پیش‌نویس دستی یا افتتاحیه قابل ویرایش است.")
        if row.version != payload.version:
            raise HTTPException(
                409,
                "سند در تب یا نشست دیگری تغییر کرده است؛ آخرین نسخه را دریافت کنید.",
            )
        rows = posting_rows(payload)
        ledger.validate_dimensions(db, company_id, rows, posting=False)
        if row.source_type == "opening" and any(
            db.get(Account, r.account).account_type in {"revenue", "expense"}
            for r in rows
        ):
            raise ledger.LedgerError("افتتاحیه فقط حساب‌های دائمی را می‌پذیرد.")
        period = finance.fiscal_period(db, company_id, payload.entry_date)
        audit.record(
            db,
            company_id,
            user.id,
            "journal.lines.replace",
            "journal_entries",
            row.id,
            {"before": entry_dict(row), "reason": "ویرایش پیش‌نویس"},
        )
        # ORM delete preserves the audited old rows and avoids stale relationship collections.
        row.lines.clear()
        db.flush()
        row.entry_date = payload.entry_date
        row.fiscal_period_id = period.id
        row.description = payload.description
        row.last_edited_by = user.id
        row.status = "draft"
        row.approved_by = None
        row.review_note = None
        row.version += 1
        row.lines = [
            JournalLine(
                company_id=company_id,
                account_id=r.account,
                line_number=i,
                debit=r.debit,
                credit=r.credit,
                description=r.name,
                contact_id=r.contact,
                project_id=r.project,
                cost_center_id=r.cost_center,
                contract_id=r.contract,
            )
            for i, r in enumerate(rows, 1)
        ]
        db.flush()
        return entry_dict(row)

    return mutate(db, company_id, user, action)


@router.post("/documents/{entry_id}/{action}")
def transition(
    company_id: UUID,
    entry_id: UUID,
    action: str,
    payload: DecisionIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if action not in {"submit", "review", "post", "reverse", "void"}:
        raise HTTPException(404, "عملیات سند معتبر نیست.")

    def change():
        row = ledger.get_entry(db, company_id, entry_id)
        if row.version != payload.version:
            raise HTTPException(409, "نسخه سند تغییر کرده است؛ دوباره بررسی کنید.")
        if action == "submit":
            ledger.submit(db, company_id, user.id, row)
        elif action == "review":
            ledger.review(
                db, company_id, user.id, row, payload.decision, payload.reason
            )
        elif action == "post":
            finance.finalize_journal(db, company_id, user.id, row)
        elif action == "reverse":
            row = ledger.reverse(
                db,
                company_id,
                user.id,
                row,
                payload.booked_on or date.today(),
                payload.reason,
            )
        elif action == "void":
            if (
                row.status not in {"draft", "rejected"}
                or row.is_void
                or not payload.reason.strip()
            ):
                raise ledger.LedgerError("لغو فقط برای پیش‌نویس و با دلیل مجاز است.")
            row.is_void = True
            row.review_note = payload.reason
            row.version += 1
            audit.record(
                db,
                company_id,
                user.id,
                "journal.void",
                "journal_entries",
                row.id,
                {"reason": payload.reason},
            )
        db.flush()
        return entry_dict(row)

    return mutate(
        db, company_id, user, change, manage=action in {"review", "post", "reverse"}
    )


@router.get("/dimensions")
def dimensions(
    company_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    access(db, company_id, user)
    return [
        {
            "id": str(r.id),
            "kind": r.kind,
            "code": r.code,
            "name": r.name,
            "is_active": r.is_active,
        }
        for r in db.scalars(
            select(Dimension)
            .where(Dimension.company_id == company_id)
            .order_by(Dimension.kind, Dimension.code)
        )
    ]


@router.post("/dimensions", status_code=201)
def add_dimension(
    company_id: UUID,
    payload: DimensionIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    def action():
        row = Dimension(company_id=company_id, **payload.model_dump())
        db.add(row)
        db.flush()
        return {"id": str(row.id)}

    return mutate(db, company_id, user, action, manage=True)


@router.patch("/dimensions/{dimension_id}")
def update_dimension(
    company_id: UUID,
    dimension_id: UUID,
    payload: DimensionIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    def action():
        row = db.scalar(
            select(Dimension).where(
                Dimension.company_id == company_id, Dimension.id == dimension_id
            )
        )
        if not row:
            raise HTTPException(404, "بُعد مالی پیدا نشد.")
        if row.kind != payload.kind or row.code != payload.code:
            raise ledger.LedgerError(
                "نوع و کد بُعد مالی پس از ایجاد قابل تغییر نیست؛ نام و وضعیت را می‌توانید تغییر دهید."
            )
        row.name = payload.name
        row.is_active = payload.is_active
        db.flush()
        return {"id": str(row.id)}

    return mutate(db, company_id, user, action, manage=True)


@router.put("/accounts/{account_id}/rules")
def account_rules(
    company_id: UUID,
    account_id: UUID,
    payload: AccountRules,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    def action():
        row = db.scalar(
            select(Account).where(
                Account.company_id == company_id, Account.id == account_id
            )
        )
        if not row:
            raise HTTPException(404, "حساب پیدا نشد.")
        if payload.is_cash_equivalent and row.account_type != "asset":
            raise ledger.LedgerError("در این نسخه، حساب نقد باید از نوع دارایی باشد.")
        for k, v in payload.model_dump().items():
            setattr(row, k, v)
        return {"id": str(row.id), "saved": True}

    return mutate(db, company_id, user, action, manage=True)


@router.post("/periods/{period_id}/control")
def period_control(
    company_id: UUID,
    period_id: UUID,
    payload: PeriodAction,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    def action():
        period = db.scalar(
            select(FiscalPeriod).where(
                FiscalPeriod.id == period_id, FiscalPeriod.company_id == company_id
            )
        )
        if not period:
            raise HTTPException(404, "دوره پیدا نشد.")
        ledger.set_period(
            db,
            company_id,
            user.id,
            period,
            payload.action,
            payload.reason,
            payload.locked_through,
        )
        return {"id": str(period.id), "status": period.status}

    return mutate(db, company_id, user, action, manage=True)


@router.post("/periods/{period_id}/rollover")
def period_rollover(
    company_id: UUID,
    period_id: UUID,
    payload: RolloverIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    def action():
        rows = {
            p.id: p
            for p in db.scalars(
                select(FiscalPeriod).where(
                    FiscalPeriod.company_id == company_id,
                    FiscalPeriod.id.in_([period_id, payload.target_period_id]),
                )
            )
        }
        if len(rows) != 2:
            raise ledger.LedgerError("دو دوره متفاوت از همین شرکت انتخاب کنید.")
        return {
            "balances": ledger.rollover(
                db, company_id, user.id, rows[period_id], rows[payload.target_period_id]
            ),
            "basis": "continuous_ledger_no_duplicate_posting",
        }

    return mutate(db, company_id, user, action, manage=True)


@router.get("/periods/{period_id}/opening")
def opening_snapshot(
    company_id: UUID,
    period_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    access(db, company_id, user)
    row = db.get(PeriodSnapshot, (company_id, period_id))
    if not row:
        raise HTTPException(404, "افتتاحیه‌ای برای این دوره ثبت نشده است.")
    return {
        "balances": row.balances,
        "source_period_id": str(row.source_period_id),
        "created_at": row.created_at,
        "basis": "continuous_ledger_snapshot",
    }


@router.delete("/periods/{period_id}/opening")
def invalidate_opening(
    company_id: UUID,
    period_id: UUID,
    reason: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    def action():
        if len(reason.strip()) < 3:
            raise ledger.LedgerError("دلیل ابطال افتتاحیه لازم است.")
        row = db.get(PeriodSnapshot, (company_id, period_id))
        if not row:
            raise HTTPException(404, "افتتاحیه پیدا نشد.")
        db.info["audit_reason"] = reason
        db.delete(row)
        return {"invalidated": True}

    return mutate(db, company_id, user, action, manage=True)


@router.post("/opening", status_code=201)
def initial_opening(
    company_id: UUID,
    payload: DraftIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    def action():
        if db.scalar(
            select(JournalEntry.id)
            .where(
                JournalEntry.company_id == company_id,
                JournalEntry.source_type == "opening",
                JournalEntry.is_void.is_(False),
            )
            .limit(1)
        ):
            raise ledger.LedgerError("افتتاحیهٔ اولیه قبلاً ایجاد شده است.")
        for posting in posting_rows(payload):
            a = db.get(Account, posting.account)
            if (
                a is None
                or a.company_id != company_id
                or a.account_type in {"revenue", "expense"}
            ):
                raise ledger.LedgerError(
                    "افتتاحیهٔ اولیه فقط حساب‌های دائمی همین شرکت را می‌پذیرد."
                )
        return entry_dict(
            finance.create_journal(
                db,
                company_id,
                user.id,
                payload.entry_date,
                payload.description,
                posting_rows(payload),
                source="opening",
            )
        )

    return mutate(db, company_id, user, action, manage=True)


@router.get("/audit")
def audit_history(
    company_id: UUID,
    offset: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if access(db, company_id, user) not in ledger.MANAGERS:
        raise HTTPException(403, "تاریخچهٔ کامل فقط برای مالک و مدیر است.")
    q = (
        select(AuditEvent)
        .where(AuditEvent.company_id == company_id)
        .order_by(AuditEvent.created_at.desc(), AuditEvent.id)
        .offset(max(0, offset))
        .limit(min(200, max(1, limit)))
    )
    return [
        {
            "id": str(r.id),
            "actor_id": str(r.actor_id) if r.actor_id else None,
            "action": r.action,
            "entity": r.entity,
            "entity_id": r.entity_id,
            "details": r.details,
            "created_at": r.created_at,
        }
        for r in db.scalars(q)
    ]
