from datetime import date
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    ForeignKeyConstraint,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Invoice(Base):
    __tablename__ = "finance_invoices"
    __table_args__ = (
        UniqueConstraint("company_id", "id"),
        UniqueConstraint("company_id", "direction", "number"),
        UniqueConstraint("journal_id"),
        ForeignKeyConstraint(["company_id"], ["companies.id"]),
        ForeignKeyConstraint(["company_id", "contact_id"], ["contacts.company_id", "contacts.id"]),
        ForeignKeyConstraint(["company_id", "journal_id"], ["journal_entries.company_id", "journal_entries.id"]),
        ForeignKeyConstraint(["created_by"], ["users.id"]),
        CheckConstraint("direction IN ('sale', 'purchase')"),
        CheckConstraint("amount > 0 AND tax >= 0 AND due_date >= issued_on"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    company_id: Mapped[UUID] = mapped_column()
    direction: Mapped[str] = mapped_column(String(10))
    number: Mapped[str] = mapped_column(String(40))
    contact_id: Mapped[UUID] = mapped_column()
    issued_on: Mapped[date] = mapped_column(Date)
    due_date: Mapped[date] = mapped_column(Date)
    description: Mapped[str] = mapped_column(String(400))
    amount: Mapped[int] = mapped_column(BigInteger)
    tax: Mapped[int] = mapped_column(BigInteger)
    tax_rate: Mapped[Decimal] = mapped_column(Numeric(7, 4))
    discount: Mapped[int] = mapped_column(BigInteger)
    created_by: Mapped[UUID] = mapped_column()
    journal_id: Mapped[UUID | None] = mapped_column()


class InvoiceLine(Base):
    __tablename__ = "finance_invoice_lines"
    __table_args__ = (
        ForeignKeyConstraint(["company_id", "invoice_id"], ["finance_invoices.company_id", "finance_invoices.id"]),
        ForeignKeyConstraint(["company_id", "account_id"], ["accounts.company_id", "accounts.id"]),
        CheckConstraint("position > 0 AND quantity > 0 AND price >= 0 AND discount >= 0 AND net >= 0"),
    )
    company_id: Mapped[UUID] = mapped_column()
    invoice_id: Mapped[UUID] = mapped_column(primary_key=True)
    position: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 6))
    price: Mapped[int] = mapped_column(BigInteger)
    discount: Mapped[int] = mapped_column(BigInteger)
    net: Mapped[int] = mapped_column(BigInteger)
    account_id: Mapped[UUID] = mapped_column()


class Payment(Base):
    __tablename__ = "finance_payments"
    __table_args__ = (
        UniqueConstraint("journal_id"),
        ForeignKeyConstraint(["company_id", "invoice_id"], ["finance_invoices.company_id", "finance_invoices.id"]),
        ForeignKeyConstraint(["company_id", "journal_id"], ["journal_entries.company_id", "journal_entries.id"]),
        ForeignKeyConstraint(["company_id", "account_id"], ["accounts.company_id", "accounts.id"]),
        CheckConstraint("amount > 0"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True)
    company_id: Mapped[UUID] = mapped_column()
    invoice_id: Mapped[UUID] = mapped_column()
    journal_id: Mapped[UUID] = mapped_column()
    account_id: Mapped[UUID] = mapped_column()
    booked_on: Mapped[date] = mapped_column(Date)
    amount: Mapped[int] = mapped_column(BigInteger)
    reference: Mapped[str] = mapped_column(String(80))


class BankMovement(Base):
    __tablename__ = "finance_bank_movements"
    __table_args__ = (
        UniqueConstraint("company_id", "account_id", "reference"),
        UniqueConstraint("line_id"),
        ForeignKeyConstraint(["company_id", "account_id"], ["accounts.company_id", "accounts.id"]),
        ForeignKeyConstraint(["company_id", "line_id"], ["journal_lines.company_id", "journal_lines.id"]),
        ForeignKeyConstraint(["created_by"], ["users.id"]),
        CheckConstraint("amount <> 0"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    company_id: Mapped[UUID] = mapped_column()
    account_id: Mapped[UUID] = mapped_column()
    booked_on: Mapped[date] = mapped_column(Date)
    reference: Mapped[str] = mapped_column(String(80))
    amount: Mapped[int] = mapped_column(BigInteger)
    created_by: Mapped[UUID] = mapped_column()
    line_id: Mapped[UUID | None] = mapped_column()
