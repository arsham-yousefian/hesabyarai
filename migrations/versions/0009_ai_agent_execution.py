"""AI agent execution metadata for approved journal drafts."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from alembic import op

revision = "0009_ai_agent_execution"
down_revision = "0008_release_workflows"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("ai_operation_proposals", sa.Column("executed_by", sa.Uuid(), nullable=True))
    op.add_column("ai_operation_proposals", sa.Column("executed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("ai_operation_proposals", sa.Column("execution_result", postgresql.JSONB(), nullable=True))
    op.create_foreign_key(
        "fk_ai_proposals_executed_by_users", "ai_operation_proposals", "users",
        ["executed_by"], ["id"], ondelete="SET NULL",
    )


def downgrade():
    op.drop_constraint("fk_ai_proposals_executed_by_users", "ai_operation_proposals", type_="foreignkey")
    op.drop_column("ai_operation_proposals", "execution_result")
    op.drop_column("ai_operation_proposals", "executed_at")
    op.drop_column("ai_operation_proposals", "executed_by")
