"""Multi-bank account registry and imported bank transactions."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
revision = "0012_banking_hub"
down_revision = "0011_ocr_document_intelligence"
branch_labels = None
depends_on = None
def upgrade():
    op.create_table("bank_accounts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("company_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("bank_name", sa.String(100), nullable=False),
        sa.Column("display_name", sa.String(120), nullable=False),
        sa.Column("account_number_masked", sa.String(40), nullable=False, server_default=""),
        sa.Column("account_number_fingerprint", sa.String(64), nullable=False),
        sa.Column("ledger_account_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider", sa.String(30), nullable=False, server_default="manual_csv"),
        sa.Column("connection_status", sa.String(24), nullable=False, server_default="manual_import"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["company_id"],["companies.id"],ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["company_id","ledger_account_id"],["accounts.company_id","accounts.id"],ondelete="RESTRICT"),
        sa.UniqueConstraint("company_id","id"), sa.UniqueConstraint("company_id","account_number_fingerprint"))
    op.create_index("ix_bank_accounts_company_active","bank_accounts",["company_id","is_active"])
    op.create_table("bank_transactions",
        sa.Column("id",postgresql.UUID(as_uuid=True),primary_key=True),
        sa.Column("company_id",postgresql.UUID(as_uuid=True),nullable=False),
        sa.Column("bank_account_id",postgresql.UUID(as_uuid=True),nullable=False),
        sa.Column("movement_id",postgresql.UUID(as_uuid=True),nullable=True),
        sa.Column("booked_on",sa.Date(),nullable=False),
        sa.Column("external_reference",sa.String(120),nullable=False),
        sa.Column("description",sa.String(400),nullable=False,server_default=""),
        sa.Column("amount",sa.BigInteger(),nullable=False),
        sa.Column("balance",sa.BigInteger(),nullable=True),
        sa.Column("created_at",sa.DateTime(timezone=True),server_default=sa.func.now(),nullable=False),
        sa.ForeignKeyConstraint(["company_id","bank_account_id"],["bank_accounts.company_id","bank_accounts.id"],ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["movement_id"],["finance_bank_movements.id"],ondelete="SET NULL"),
        sa.UniqueConstraint("company_id","bank_account_id","external_reference"),
        sa.CheckConstraint("amount <> 0"))
    op.create_index("ix_bank_transactions_company_date","bank_transactions",["company_id","booked_on"])
def downgrade():
    op.drop_index("ix_bank_transactions_company_date",table_name="bank_transactions")
    op.drop_table("bank_transactions")
    op.drop_index("ix_bank_accounts_company_active",table_name="bank_accounts")
    op.drop_table("bank_accounts")
