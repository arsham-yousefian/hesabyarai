"""Add membership status constraint and lookup index."""
from alembic import op
import sqlalchemy as sa

revision = "0002_memberships"
down_revision = "0001_initial"
branch_labels = None
depends_on = None

def upgrade():
    op.create_check_constraint(
        "ck_company_members_status",
        "company_members",
        "status IN ('active','suspended','invited')",
    )
    op.create_index(
        "ix_company_members_user_status",
        "company_members",
        ["user_id", "status"],
    )

def downgrade():
    op.drop_index("ix_company_members_user_status", table_name="company_members")
    op.drop_constraint("ck_company_members_status", "company_members", type_="check")
