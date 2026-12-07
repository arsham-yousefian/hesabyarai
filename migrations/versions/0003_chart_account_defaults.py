"""Add company-scoped default account assignments."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision = "0003_chart_defaults"
down_revision = "0002_memberships"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "account_defaults",
        sa.Column("company_id", UUID(as_uuid=True), primary_key=True),
        sa.Column("purpose", sa.String(40), primary_key=True),
        sa.Column("account_id", UUID(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["company_id", "account_id"],
            ["accounts.company_id", "accounts.id"],
            name="fk_account_defaults_company_account",
        ),
    )
    op.create_index("ix_account_defaults_account", "account_defaults", ["company_id", "account_id"])


def downgrade():
    op.drop_table("account_defaults")
