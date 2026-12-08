from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.schemas.financial import JournalIn
from app.services.finance import InvoiceItem, price_invoice


def test_journal_payload_accepts_balanced_multi_line_document():
    payload = JournalIn(
        entry_date=date(2026, 12, 8),
        description="ثبت فروش نقدی",
        lines=[
            {"account_id": uuid4(), "debit": 1_000_000, "credit": 0},
            {"account_id": uuid4(), "debit": 0, "credit": 600_000},
            {"account_id": uuid4(), "debit": 0, "credit": 400_000},
        ],
    )
    assert len(payload.lines) == 3


def test_journal_payload_rejects_unbalanced_document():
    with pytest.raises(ValidationError):
        JournalIn(
            entry_date=date(2026, 12, 8),
            description="سند نامتوازن",
            lines=[
                {"account_id": uuid4(), "debit": 1_000, "credit": 0},
                {"account_id": uuid4(), "debit": 0, "credit": 900},
            ],
        )


def test_journal_payload_rejects_line_with_both_sides():
    with pytest.raises(ValidationError):
        JournalIn(
            entry_date=date(2026, 12, 8),
            description="ردیف نامعتبر",
            lines=[
                {"account_id": uuid4(), "debit": 1_000, "credit": 0},
                {"account_id": uuid4(), "debit": 100, "credit": 100},
            ],
        )


def test_invoice_pricing_applies_line_discount_header_discount_and_tax():
    items = [
        InvoiceItem("خدمات طراحی", Decimal("2"), 1_000_000, 100_000, uuid4()),
        InvoiceItem("پشتیبانی", Decimal("1.5"), 2_000_000, 0, uuid4()),
    ]
    nets, tax = price_invoice(items, discount=100_000, tax_rate=Decimal("10"))
    assert sum(nets) == 4_800_000
    assert tax == 480_000


def test_invoice_pricing_rejects_discount_above_line_total():
    items = [InvoiceItem("قلم", Decimal("1"), 100, 101, uuid4())]
    with pytest.raises(Exception):
        price_invoice(items, discount=0, tax_rate=Decimal("0"))
