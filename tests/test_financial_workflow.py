from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.models.accounting import Account, AccountDefault, Contact
from app.services import finance
from app.services.finance import InvoiceItem


def test_customer_to_invoice_receipt_and_financial_report(db, seed_company):
    """Full service-level accounting flow; requires TEST_DATABASE_URL PostgreSQL."""
    company, user, _period, cash, sales = seed_company
    receivables = Account(
        company_id=company.id, code="120101", name="Trade receivables",
        account_type="asset", normal_balance="debit", level=3, is_group=False,
    )
    customer = Contact(company_id=company.id, name="Demo customer", contact_type="customer")
    db.add_all([receivables, customer])
    db.flush()
    db.add_all([
        AccountDefault(company_id=company.id, purpose="receivables", account_id=receivables.id),
        AccountDefault(company_id=company.id, purpose="cash", account_id=cash.id),
    ])
    db.flush()

    invoice_id = uuid4()
    invoice = finance.new_invoice(
        db, company.id, user.id, "sale", invoice_id, "S-0001", customer.id,
        date(2026, 3, 10), date(2026, 3, 20), "Consulting services",
        [InvoiceItem("Implementation", Decimal("1"), 1_000_000, 0, sales.id)],
        0, Decimal("0"),
    )
    finance.issue_invoice(db, company.id, user.id, invoice)
    finance.settle_invoice(
        db, company.id, user.id, invoice, uuid4(), "cash", 400_000,
        date(2026, 3, 12), "RCPT-0001",
    )
    db.flush()

    assert invoice.amount == 1_000_000
    assert finance.total_settled(db, company.id, invoice.id) == 400_000
    assert invoice.amount - finance.total_settled(db, company.id, invoice.id) == 600_000

    rows = finance.report_balances(db, company.id)
    balances = {row.id: row for row in rows}
    assert balances[cash.id].debit == 400_000
    assert balances[receivables.id].debit == 1_000_000
    assert balances[receivables.id].credit == 400_000
    assert balances[sales.id].credit == 1_000_000
    assert sum(int(row.debit or 0) for row in rows) == sum(int(row.credit or 0) for row in rows)
