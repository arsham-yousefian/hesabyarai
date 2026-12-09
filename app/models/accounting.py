from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.identity import Company, User

import uuid
from datetime import date, datetime
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base


class Account(Base):
    __tablename__ = "accounts"
    __table_args__ = (
        UniqueConstraint("company_id", "id", name="uq_accounts_company_id_id"),
        UniqueConstraint("company_id", "code", name="uq_accounts_company_code"),
        ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(
            ["company_id", "parent_id"], ["accounts.company_id", "accounts.id"]
        ),
        CheckConstraint(
            "account_type IN ('asset','liability','equity','revenue','expense')",
            name="ck_accounts_type",
        ),
        CheckConstraint(
            "normal_balance IN ('debit','credit')", name="ck_accounts_normal_balance"
        ),
        CheckConstraint("level >= 1", name="ck_accounts_level_positive"),
        Index("ix_accounts_company_active", "company_id", "is_active"),
    )
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    company_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    account_type: Mapped[str] = mapped_column(String(20), nullable=False)
    normal_balance: Mapped[str] = mapped_column(String(10), nullable=False)
    level: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_group: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_cash_equivalent: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false"
    )
    requires_contact: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false"
    )
    requires_project: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false"
    )
    requires_cost_center: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false"
    )
    company: Mapped["Company"] = relationship(back_populates="accounts")
    # Composite tenant keys constrain reads; only the specific reference ID is synchronized.
    parent: Mapped["Account | None"] = relationship(
        primaryjoin="and_(foreign(Account.parent_id) == remote(Account.id), Account.company_id == remote(Account.company_id))",
        back_populates="children",
    )
    children: Mapped[list["Account"]] = relationship(
        primaryjoin="and_(Account.id == foreign(remote(Account.parent_id)), Account.company_id == remote(Account.company_id))",
        back_populates="parent",
    )
    journal_lines: Mapped[list["JournalLine"]] = relationship(
        primaryjoin="and_(Account.id == foreign(JournalLine.account_id), Account.company_id == JournalLine.company_id)",
        back_populates="account",
    )


class AccountDefault(Base):
    __tablename__ = "account_defaults"
    __table_args__ = (
        ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(
            ["company_id", "account_id"],
            ["accounts.company_id", "accounts.id"],
            name="fk_account_defaults_company_account",
        ),
        Index("ix_account_defaults_account", "company_id", "account_id"),
    )
    company_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    purpose: Mapped[str] = mapped_column(String(40), primary_key=True)
    account_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)


class FiscalPeriod(Base):
    __tablename__ = "fiscal_periods"
    __table_args__ = (
        UniqueConstraint("company_id", "id", name="uq_fiscal_periods_company_id_id"),
        UniqueConstraint("company_id", "name", name="uq_fiscal_periods_company_name"),
        ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        CheckConstraint("end_date >= start_date", name="ck_fiscal_period_dates"),
        CheckConstraint("status IN ('open','closed')", name="ck_fiscal_period_status"),
        CheckConstraint("locked_through IS NULL OR locked_through BETWEEN start_date AND end_date",name="ck_fiscal_lock_date"),
    )
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    company_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="open")
    locked_through: Mapped[date | None] = mapped_column(Date)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    company: Mapped["Company"] = relationship()
    journal_entries: Mapped[list["JournalEntry"]] = relationship(
        primaryjoin="and_(FiscalPeriod.id == foreign(JournalEntry.fiscal_period_id), FiscalPeriod.company_id == JournalEntry.company_id)",
        back_populates="fiscal_period",
    )


class Contact(Base):
    __tablename__ = "contacts"
    __table_args__ = (
        UniqueConstraint("company_id", "id", name="uq_contacts_company_id_id"),
        ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        CheckConstraint(
            "contact_type IN ('customer','supplier','both','other')",
            name="ck_contacts_type",
        ),
        Index("ix_contacts_company_name", "company_id", "name"),
    )
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    company_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    contact_type: Mapped[str] = mapped_column(
        String(20), nullable=False, default="other"
    )
    national_id: Mapped[str | None] = mapped_column(String(20))
    phone: Mapped[str | None] = mapped_column(String(30))
    email: Mapped[str | None] = mapped_column(String(320))
    address: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    company: Mapped["Company"] = relationship(back_populates="contacts")
    journal_lines: Mapped[list["JournalLine"]] = relationship(
        primaryjoin="and_(Contact.id == foreign(JournalLine.contact_id), Contact.company_id == JournalLine.company_id)",
        back_populates="contact",
    )


class JournalEntry(Base):
    __tablename__ = "journal_entries"
    __table_args__ = (
        UniqueConstraint("company_id", "id", name="uq_journal_entries_company_id_id"),
        UniqueConstraint(
            "company_id", "entry_number", name="uq_journal_entries_company_number"
        ),
        ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(
            ["company_id", "fiscal_period_id"],
            ["fiscal_periods.company_id", "fiscal_periods.id"],
        ),
        ForeignKeyConstraint(["created_by"], ["users.id"]),
        ForeignKeyConstraint(["approved_by"], ["users.id"]),
        ForeignKeyConstraint(
            ["company_id", "reversal_of_id"],
            ["journal_entries.company_id", "journal_entries.id"],
        ),
        CheckConstraint(
            "status IN ('draft','pending_approval','approved','posted','reversed','rejected')",
            name="ck_journal_entries_status",
        ),
        CheckConstraint("entry_number > 0", name="ck_journal_entries_number_positive"),
        CheckConstraint("version > 0",name="ck_journal_version_positive"),
        Index("ix_journal_entries_company_date", "company_id", "entry_date"),
    )
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    company_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    fiscal_period_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False
    )
    entry_number: Mapped[int] = mapped_column(BigInteger, nullable=False)
    entry_date: Mapped[date] = mapped_column(Date, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    is_void: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false"
    )
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    review_note: Mapped[str | None] = mapped_column(Text)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source_type: Mapped[str | None] = mapped_column(String(40))
    source_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    created_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    last_edited_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reversal_of_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    company: Mapped["Company"] = relationship(back_populates="journal_entries")
    fiscal_period: Mapped["FiscalPeriod"] = relationship(
        primaryjoin="and_(FiscalPeriod.id == foreign(JournalEntry.fiscal_period_id), FiscalPeriod.company_id == JournalEntry.company_id)",
        back_populates="journal_entries",
    )
    creator: Mapped["User"] = relationship(foreign_keys=[created_by])
    approver: Mapped["User | None"] = relationship(foreign_keys=[approved_by])
    reversal_of: Mapped["JournalEntry | None"] = relationship(
        primaryjoin="and_(foreign(JournalEntry.reversal_of_id) == remote(JournalEntry.id), JournalEntry.company_id == remote(JournalEntry.company_id))"
    )
    lines: Mapped[list["JournalLine"]] = relationship(
        back_populates="entry",
        cascade="all, delete-orphan",
        order_by="JournalLine.line_number",
    )


class JournalLine(Base):
    __tablename__ = "journal_lines"
    __table_args__ = (
        UniqueConstraint("company_id", "id", name="uq_journal_lines_company_id_id"),
        ForeignKeyConstraint(
            ["company_id", "journal_entry_id"],
            ["journal_entries.company_id", "journal_entries.id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["company_id", "account_id"], ["accounts.company_id", "accounts.id"]
        ),
        ForeignKeyConstraint(
            ["company_id", "contact_id"], ["contacts.company_id", "contacts.id"]
        ),
        CheckConstraint(
            "debit >= 0 AND credit >= 0", name="ck_journal_lines_nonnegative"
        ),
        CheckConstraint(
            "(debit > 0 AND credit = 0) OR (credit > 0 AND debit = 0)",
            name="ck_journal_lines_one_side_only",
        ),
        CheckConstraint("line_number > 0", name="ck_journal_lines_number_positive"),
        UniqueConstraint(
            "journal_entry_id", "line_number", name="uq_journal_line_number"
        ),
        ForeignKeyConstraint(
            ["company_id", "project_id"],
            ["ledger_dimensions.company_id", "ledger_dimensions.id"],
            name="fk_line_project_id",
        ),
        ForeignKeyConstraint(
            ["company_id", "cost_center_id"],
            ["ledger_dimensions.company_id", "ledger_dimensions.id"],
            name="fk_line_cost_center_id",
        ),
        ForeignKeyConstraint(
            ["company_id", "contract_id"],
            ["ledger_dimensions.company_id", "ledger_dimensions.id"],
            name="fk_line_contract_id",
        ),
        Index("ix_journal_lines_company_account", "company_id", "account_id"),
        Index("ix_journal_lines_company_contact", "company_id", "contact_id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    company_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    journal_entry_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False
    )
    account_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    contact_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    project_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    cost_center_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    contract_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    line_number: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    debit: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    credit: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    entry: Mapped["JournalEntry"] = relationship(back_populates="lines")
    account: Mapped["Account"] = relationship(
        primaryjoin="and_(Account.id == foreign(JournalLine.account_id), Account.company_id == JournalLine.company_id)",
        back_populates="journal_lines",
    )
    contact: Mapped["Contact | None"] = relationship(
        primaryjoin="and_(Contact.id == foreign(JournalLine.contact_id), Contact.company_id == JournalLine.company_id)",
        back_populates="journal_lines",
    )
