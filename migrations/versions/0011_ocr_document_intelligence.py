"""OCR document intake and human-reviewed journal drafts."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0011_ocr_document_intelligence"
down_revision = "0010_rag_financial_intelligence"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table(
        "ocr_documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("company_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("uploaded_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(240), nullable=False),
        sa.Column("content_type", sa.String(80), nullable=False),
        sa.Column("file_name", sa.String(240), nullable=False),
        sa.Column("file_sha256", sa.String(64), nullable=False),
        sa.Column("file_bytes", sa.LargeBinary(), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("ocr_text", sa.Text(), nullable=False),
        sa.Column("extracted_data", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("reviewed_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("journal_entry_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploaded_by"], ["users.id"], ondelete="RESTRICT"),
    )
    op.create_index("ix_ocr_documents_company_created", "ocr_documents", ["company_id", "created_at"])
    op.create_index("ix_ocr_documents_company_status", "ocr_documents", ["company_id", "status"])
    op.create_unique_constraint("uq_ocr_documents_company_hash", "ocr_documents", ["company_id", "file_sha256"])

def downgrade():
    op.drop_constraint("uq_ocr_documents_company_hash", "ocr_documents", type_="unique")
    op.drop_index("ix_ocr_documents_company_status", table_name="ocr_documents")
    op.drop_index("ix_ocr_documents_company_created", table_name="ocr_documents")
    op.drop_table("ocr_documents")
