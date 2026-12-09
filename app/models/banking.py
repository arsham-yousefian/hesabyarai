from datetime import datetime
from uuid import UUID, uuid4
from sqlalchemy import BigInteger, Date, DateTime, ForeignKeyConstraint, Index, String, UniqueConstraint, func, CheckConstraint
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base

class BankAccount(Base):
    __tablename__ = "bank_accounts"
    __table_args__ = (
        ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(["company_id", "ledger_account_id"], ["accounts.company_id", "accounts.id"], ondelete="RESTRICT"),
        UniqueConstraint("company_id", "id"),
        UniqueConstraint("company_id", "account_number_fingerprint"),
        Index("ix_bank_accounts_company_active", "company_id", "is_active"),
    )
    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    company_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    bank_name: Mapped[str] = mapped_column(String(100), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    account_number_masked: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    account_number_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    ledger_account_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    provider: Mapped[str] = mapped_column(String(30), nullable=False, default="manual_csv")
    connection_status: Mapped[str] = mapped_column(String(24), nullable=False, default="manual_import")
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

class BankTransaction(Base):
    __tablename__ = "bank_transactions"
    __table_args__ = (
        ForeignKeyConstraint(["company_id", "bank_account_id"], ["bank_accounts.company_id", "bank_accounts.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(["movement_id"], ["finance_bank_movements.id"], ondelete="SET NULL"),
        UniqueConstraint("company_id", "bank_account_id", "external_reference"),
        Index("ix_bank_transactions_company_date", "company_id", "booked_on"),
        CheckConstraint("amount <> 0"),
    )
    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    company_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    bank_account_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    movement_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    booked_on: Mapped[object] = mapped_column(Date, nullable=False)
    external_reference: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(String(400), nullable=False, default="")
    amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    balance: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
