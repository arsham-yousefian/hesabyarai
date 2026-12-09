from datetime import date
import pytest
from sqlalchemy.exc import IntegrityError
from app.models.identity import Company
from app.models.accounting import Account, JournalEntry, JournalLine
from app.services.accounting import AccountingValidationError, validate_entry


def test_cross_company_account_reference_is_rejected(db, seed_company):
    company_a, user, period, _, _ = seed_company
    company_b = Company(name="Other company")
    db.add(company_b)
    db.flush()
    foreign_account = Account(
        company_id=company_b.id,
        code="1101",
        name="Foreign cash",
        account_type="asset",
        normal_balance="debit",
    )
    db.add(foreign_account)
    db.flush()
    entry = JournalEntry(
        company_id=company_a.id,
        fiscal_period_id=period.id,
        entry_number=1,
        entry_date=date(2026, 3, 1),
        description="Tenant isolation",
        created_by=user.id,
    )
    db.add(entry)
    db.flush()
    db.add(
        JournalLine(
            company_id=company_a.id,
            journal_entry_id=entry.id,
            account_id=foreign_account.id,
            line_number=1,
            debit=100,
            credit=0,
        )
    )
    with pytest.raises(IntegrityError):
        db.flush()


def test_balanced_entry_passes(db, seed_company):
    company, user, period, cash, sales = seed_company
    entry = JournalEntry(
        company_id=company.id,
        fiscal_period_id=period.id,
        entry_number=2,
        entry_date=date(2026, 3, 1),
        description="Balanced",
        created_by=user.id,
        lines=[
            JournalLine(
                company_id=company.id,
                account_id=cash.id,
                line_number=1,
                debit=5000,
                credit=0,
            ),
            JournalLine(
                company_id=company.id,
                account_id=sales.id,
                line_number=2,
                debit=0,
                credit=5000,
            ),
        ],
    )
    validate_entry(entry)


def test_unbalanced_entry_fails_service_validation(db, seed_company):
    company, user, period, cash, sales = seed_company
    entry = JournalEntry(
        company_id=company.id,
        fiscal_period_id=period.id,
        entry_number=3,
        entry_date=date(2026, 3, 1),
        description="Unbalanced",
        created_by=user.id,
        lines=[
            JournalLine(
                company_id=company.id,
                account_id=cash.id,
                line_number=1,
                debit=5000,
                credit=0,
            ),
            JournalLine(
                company_id=company.id,
                account_id=sales.id,
                line_number=2,
                debit=0,
                credit=4500,
            ),
        ],
    )
    with pytest.raises(AccountingValidationError):
        validate_entry(entry)


def test_line_cannot_have_both_sides(db, seed_company):
    company, user, period, cash, _ = seed_company
    entry = JournalEntry(
        company_id=company.id,
        fiscal_period_id=period.id,
        entry_number=4,
        entry_date=date(2026, 3, 1),
        description="Bad line",
        created_by=user.id,
    )
    db.add(entry)
    db.flush()
    db.add(
        JournalLine(
            company_id=company.id,
            journal_entry_id=entry.id,
            account_id=cash.id,
            line_number=1,
            debit=100,
            credit=100,
        )
    )
    with pytest.raises(IntegrityError):
        db.flush()


def test_posted_entry_must_balance_at_database_constraint_check(db, seed_company):
    from sqlalchemy import text

    company, user, period, cash, sales = seed_company
    entry = JournalEntry(
        company_id=company.id,
        fiscal_period_id=period.id,
        entry_number=5,
        entry_date=date(2026, 3, 1),
        description="DB balance trigger",
        created_by=user.id,
        status="draft",
        lines=[
            JournalLine(
                company_id=company.id,
                account_id=cash.id,
                line_number=1,
                debit=1000,
                credit=0,
            ),
            JournalLine(
                company_id=company.id,
                account_id=sales.id,
                line_number=2,
                debit=0,
                credit=900,
            ),
        ],
    )
    db.add(entry)
    db.flush()
    entry.status = "posted"
    db.flush()
    with pytest.raises(IntegrityError):
        db.execute(
            text(
                "SET CONSTRAINTS trg_journal_entry_balance, trg_journal_line_balance IMMEDIATE"
            )
        )


def test_posted_entry_header_cannot_be_deleted(db, seed_company):
    company, user, period, cash, sales = seed_company
    entry = JournalEntry(
        company_id=company.id,
        fiscal_period_id=period.id,
        entry_number=6,
        entry_date=date(2026, 3, 1),
        description="Immutable posted",
        created_by=user.id,
        status="draft",
        lines=[
            JournalLine(
                company_id=company.id,
                account_id=cash.id,
                line_number=1,
                debit=1000,
                credit=0,
            ),
            JournalLine(
                company_id=company.id,
                account_id=sales.id,
                line_number=2,
                debit=0,
                credit=1000,
            ),
        ],
    )
    db.add(entry)
    db.flush()
    entry.status = "posted"
    db.flush()
    db.delete(entry)
    with pytest.raises(IntegrityError):
        db.flush()


def test_posted_entry_lines_cannot_be_changed(db, seed_company):
    company, user, period, cash, sales = seed_company
    entry = JournalEntry(
        company_id=company.id,
        fiscal_period_id=period.id,
        entry_number=7,
        entry_date=date(2026, 3, 1),
        description="Immutable lines",
        created_by=user.id,
        status="draft",
        lines=[
            JournalLine(
                company_id=company.id,
                account_id=cash.id,
                line_number=1,
                debit=1000,
                credit=0,
            ),
            JournalLine(
                company_id=company.id,
                account_id=sales.id,
                line_number=2,
                debit=0,
                credit=1000,
            ),
        ],
    )
    db.add(entry)
    db.flush()
    entry.status = "posted"
    db.flush()
    entry.lines[0].debit = 1200
    with pytest.raises(IntegrityError):
        db.flush()
