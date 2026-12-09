from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload
from app.models.accounting import Account, JournalEntry


class AccountingValidationError(ValueError):
    pass


def validate_entry(entry: JournalEntry) -> None:
    if len(entry.lines) < 2:
        raise AccountingValidationError(
            "A journal entry must contain at least two lines."
        )
    debit = sum(line.debit for line in entry.lines)
    credit = sum(line.credit for line in entry.lines)
    if debit <= 0 or debit != credit:
        raise AccountingValidationError(
            f"Unbalanced journal entry: debit={debit}, credit={credit}."
        )
    if any(line.debit < 0 or line.credit < 0 for line in entry.lines):
        raise AccountingValidationError("Debit and credit cannot be negative.")
    if any((line.debit == 0) == (line.credit == 0) for line in entry.lines):
        raise AccountingValidationError(
            "Each line must have exactly one positive side."
        )


def post_entry(session: Session, *, company_id, entry_id) -> JournalEntry:
    entry = session.scalar(
        select(JournalEntry)
        .where(JournalEntry.id == entry_id, JournalEntry.company_id == company_id)
        .options(
            selectinload(JournalEntry.lines), selectinload(JournalEntry.fiscal_period)
        )
        .with_for_update()
    )
    if entry is None:
        raise LookupError("Journal entry not found in this company.")
    if entry.status not in {"approved", "draft"}:
        raise AccountingValidationError(
            f"Cannot post an entry in status '{entry.status}'."
        )
    from app.services.ledger import (
        period_for,
        validate_dimensions,
        postings_of,
        HISTORICAL_SOURCES,
    )

    period_for(session, company_id, entry.entry_date)
    validate_dimensions(
        session,
        company_id,
        postings_of(entry),
        allow_inactive=entry.source_type in HISTORICAL_SOURCES,
    )
    if entry.fiscal_period.status != "open":
        raise AccountingValidationError("The fiscal period is closed.")
    if not (
        entry.fiscal_period.start_date
        <= entry.entry_date
        <= entry.fiscal_period.end_date
    ):
        raise AccountingValidationError("Entry date is outside its fiscal period.")
    validate_entry(entry)
    account_ids = {line.account_id for line in entry.lines}
    accounts = session.scalars(
        select(Account)
        .where(Account.company_id == company_id, Account.id.in_(account_ids))
        .order_by(Account.id)
        .with_for_update(read=True)
    ).all()
    if len(accounts) != len(account_ids) or any(
        account.is_group
        or (not account.is_active and entry.source_type not in HISTORICAL_SOURCES)
        for account in accounts
    ):
        raise AccountingValidationError(
            "Journal lines require active posting accounts in the company."
        )
    if entry.is_void:
        raise AccountingValidationError("Voided entries cannot be posted.")
    entry.version += 1
    entry.status = "posted"
    entry.posted_at = datetime.now(timezone.utc)
    session.flush()
    return entry
