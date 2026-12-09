"""Company-scoped RAG corpus for financial intelligence."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0010_rag_financial_intelligence"
down_revision = "0009_ai_agent_execution"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "rag_documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("company_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(240), nullable=False),
        sa.Column("source_type", sa.String(40), nullable=False),
        sa.Column("source_ref", sa.String(160), nullable=True),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("company_id", "id", name="uq_rag_documents_company_id_id"),
        sa.UniqueConstraint("company_id", "content_hash", name="uq_rag_document_company_hash"),
    )
    op.create_index("ix_rag_documents_company_created", "rag_documents", ["company_id", "created_at"])
    op.create_table(
        "rag_chunks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("company_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("token_estimate", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["company_id", "document_id"], ["rag_documents.company_id", "rag_documents.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_rag_chunks_company_document", "rag_chunks", ["company_id", "document_id"])


def downgrade():
    op.drop_index("ix_rag_chunks_company_document", table_name="rag_chunks")
    op.drop_table("rag_chunks")
    op.drop_index("ix_rag_documents_company_created", table_name="rag_documents")
    op.drop_table("rag_documents")
