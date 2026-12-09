"""Ledger lifecycle, dimensions, period controls and append-only audit.

Revision ID: 0007_ledger_control
Revises: 0006_ai_workspace
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSONB

revision = "0007_ledger_control"
down_revision = "0006_ai_workspace"
branch_labels = None
depends_on = None


def upgrade():
    for name in [
        "is_cash_equivalent",
        "requires_contact",
        "requires_project",
        "requires_cost_center",
    ]:
        op.add_column(
            "accounts",
            sa.Column(name, sa.Boolean(), nullable=False, server_default=sa.false()),
        )
    # Infer all existing treasury descendants, including second/third bank accounts.
    op.execute("""WITH RECURSIVE cash_tree AS (
        SELECT a.company_id,a.id FROM accounts a WHERE a.code='11'
        UNION SELECT a.company_id,a.id FROM accounts a JOIN account_defaults d ON d.company_id=a.company_id AND d.account_id=a.id WHERE d.purpose IN ('bank','cash')
        UNION SELECT c.company_id,c.id FROM accounts c JOIN cash_tree p ON c.company_id=p.company_id AND c.parent_id=p.id)
        UPDATE accounts SET is_cash_equivalent=true WHERE (company_id,id) IN (SELECT company_id,id FROM cash_tree)""")
    for name, typ in [
        ("locked_through", sa.Date()),
        ("closed_at", sa.DateTime(timezone=True)),
        ("closed_by", UUID()),
    ]:
        op.add_column("fiscal_periods", sa.Column(name, typ))
    op.add_column(
        "journal_entries",
        sa.Column("is_void", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "journal_entries",
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column("journal_entries", sa.Column("last_edited_by", UUID()))
    op.add_column("journal_entries", sa.Column("review_note", sa.Text()))
    op.add_column(
        "journal_entries", sa.Column("submitted_at", sa.DateTime(timezone=True))
    )
    op.create_check_constraint(
        "ck_journal_version_positive", "journal_entries", "version > 0"
    )
    op.create_check_constraint(
        "ck_fiscal_lock_date",
        "fiscal_periods",
        "locked_through IS NULL OR locked_through BETWEEN start_date AND end_date",
    )
    op.create_index(
        "uq_single_reversal",
        "journal_entries",
        ["company_id", "reversal_of_id"],
        unique=True,
        postgresql_where=sa.text("reversal_of_id IS NOT NULL"),
    )
    op.create_table(
        "ledger_dimensions",
        sa.Column("id", UUID(), primary_key=True),
        sa.Column("company_id", UUID(), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
        sa.UniqueConstraint("company_id", "id"),
        sa.UniqueConstraint("company_id", "kind", "code"),
        sa.CheckConstraint("kind IN ('project','cost_center','contract')"),
    )
    for name in ["project_id", "cost_center_id", "contract_id"]:
        op.add_column("journal_lines", sa.Column(name, UUID()))
        op.create_foreign_key(
            "fk_line_" + name,
            "journal_lines",
            "ledger_dimensions",
            ["company_id", name],
            ["company_id", "id"],
        )
    op.create_table(
        "ledger_audit_events",
        sa.Column("id", UUID(), primary_key=True),
        sa.Column("company_id", UUID(), nullable=False),
        sa.Column("actor_id", UUID()),
        sa.Column("action", sa.String(80), nullable=False),
        sa.Column("entity", sa.String(80), nullable=False),
        sa.Column("entity_id", sa.String(100), nullable=False),
        sa.Column("details", JSONB(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"]),
    )
    op.create_index(
        "ix_ledger_audit_company", "ledger_audit_events", ["company_id", "created_at"]
    )
    op.create_table(
        "ledger_mutation_receipts",
        sa.Column("company_id", UUID(), primary_key=True),
        sa.Column("key", sa.String(160), primary_key=True),
        sa.Column("actor_id", UUID(), nullable=False),
        sa.Column("path", sa.String(250), nullable=False),
        sa.Column("payload_hash", sa.String(64), nullable=False),
        sa.Column("result", JSONB(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
    )
    op.create_table(
        "ledger_period_snapshots",
        sa.Column("company_id", UUID(), primary_key=True),
        sa.Column("period_id", UUID(), primary_key=True),
        sa.Column("balances", JSONB(), nullable=False),
        sa.Column("source_period_id", UUID()),
        sa.Column("created_by", UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(
            ["company_id", "period_id"],
            ["fiscal_periods.company_id", "fiscal_periods.id"],
        ),
    )
    op.execute("""CREATE FUNCTION ledger_audit_immutable() RETURNS trigger AS $$ BEGIN RAISE EXCEPTION 'Audit history is append only' USING ERRCODE='23514'; END; $$ LANGUAGE plpgsql;
      CREATE TRIGGER trg_ledger_audit_immutable BEFORE UPDATE OR DELETE ON ledger_audit_events FOR EACH ROW EXECUTE FUNCTION ledger_audit_immutable();""")
    # Defense in depth; preserve and extend the original posted-entry protection.
    op.execute("""CREATE FUNCTION ledger_extended_guard() RETURNS trigger AS $$
    DECLARE p fiscal_periods%ROWTYPE; e journal_entries%ROWTYPE;
    BEGIN
      IF TG_TABLE_NAME='journal_entries' THEN
        IF TG_OP='UPDATE' AND OLD.status='posted' AND NEW IS DISTINCT FROM OLD THEN RAISE EXCEPTION 'Posted entry is immutable' USING ERRCODE='23514'; END IF;
        IF NEW.status='posted' AND (TG_OP='INSERT' OR OLD.status IS DISTINCT FROM NEW.status) THEN
          IF NEW.is_void THEN RAISE EXCEPTION 'Voided entry cannot be posted' USING ERRCODE='23514'; END IF;
          SELECT * INTO p FROM fiscal_periods WHERE id=NEW.fiscal_period_id AND company_id=NEW.company_id FOR SHARE;
          IF p.status<>'open' OR NEW.entry_date NOT BETWEEN p.start_date AND p.end_date OR (p.locked_through IS NOT NULL AND NEW.entry_date<=p.locked_through) THEN RAISE EXCEPTION 'Fiscal period is closed or locked' USING ERRCODE='23514'; END IF;
          IF EXISTS(SELECT 1 FROM journal_lines l JOIN accounts a ON a.company_id=l.company_id AND a.id=l.account_id
            WHERE l.company_id=NEW.company_id AND l.journal_entry_id=NEW.id AND
            (a.is_group OR (a.requires_contact AND l.contact_id IS NULL) OR (a.requires_project AND l.project_id IS NULL) OR (a.requires_cost_center AND l.cost_center_id IS NULL)))
            THEN RAISE EXCEPTION 'Missing required account dimension' USING ERRCODE='23514'; END IF;
          IF NEW.source_type IS NULL OR NEW.source_type NOT IN ('closing','closing_reversal','reversal') THEN
            IF EXISTS(SELECT 1 FROM journal_lines l JOIN accounts a ON a.company_id=l.company_id AND a.id=l.account_id
              LEFT JOIN contacts c ON c.company_id=l.company_id AND c.id=l.contact_id
              LEFT JOIN ledger_dimensions d ON d.company_id=l.company_id AND d.id IN (l.project_id,l.cost_center_id,l.contract_id)
              WHERE l.company_id=NEW.company_id AND l.journal_entry_id=NEW.id AND (NOT a.is_active OR c.is_active=false OR d.is_active=false))
              THEN RAISE EXCEPTION 'Inactive posting reference' USING ERRCODE='23514'; END IF;
          END IF;
        END IF;
      ELSE
        IF EXISTS(SELECT 1 FROM ledger_dimensions d WHERE d.company_id=NEW.company_id AND
          ((d.id=NEW.project_id AND d.kind<>'project') OR (d.id=NEW.cost_center_id AND d.kind<>'cost_center') OR (d.id=NEW.contract_id AND d.kind<>'contract')))
          THEN RAISE EXCEPTION 'Incorrect dimension kind' USING ERRCODE='23514'; END IF;
        IF TG_OP='UPDATE' AND OLD.journal_entry_id IS DISTINCT FROM NEW.journal_entry_id THEN
          SELECT * INTO e FROM journal_entries WHERE id=OLD.journal_entry_id;
          IF e.status='posted' THEN RAISE EXCEPTION 'Posted lines cannot be moved' USING ERRCODE='23514'; END IF;
        END IF;
      END IF;
      RETURN NEW;
    END; $$ LANGUAGE plpgsql;
    CREATE TRIGGER trg_extended_entry_guard BEFORE INSERT OR UPDATE ON journal_entries FOR EACH ROW EXECUTE FUNCTION ledger_extended_guard();
    CREATE TRIGGER trg_extended_line_guard BEFORE INSERT OR UPDATE ON journal_lines FOR EACH ROW EXECUTE FUNCTION ledger_extended_guard();""")


def downgrade():
    op.execute(
        "DROP TRIGGER trg_extended_line_guard ON journal_lines; DROP TRIGGER trg_extended_entry_guard ON journal_entries; DROP FUNCTION ledger_extended_guard();"
    )
    op.execute(
        "DROP TRIGGER trg_ledger_audit_immutable ON ledger_audit_events; DROP FUNCTION ledger_audit_immutable();"
    )
    for name in [
        "ledger_period_snapshots",
        "ledger_mutation_receipts",
        "ledger_audit_events",
    ]:
        op.drop_table(name)
    for name in ["project_id", "cost_center_id", "contract_id"]:
        op.drop_column("journal_lines", name)
    op.drop_table("ledger_dimensions")
    op.drop_constraint("ck_fiscal_lock_date", "fiscal_periods")
    op.drop_constraint("ck_journal_version_positive", "journal_entries")
    op.drop_index("uq_single_reversal", table_name="journal_entries")
    for name in ["is_void", "version", "review_note", "submitted_at", "last_edited_by"]:
        op.drop_column("journal_entries", name)
    for name in ["locked_through", "closed_at", "closed_by"]:
        op.drop_column("fiscal_periods", name)
    for name in [
        "is_cash_equivalent",
        "requires_contact",
        "requires_project",
        "requires_cost_center",
    ]:
        op.drop_column("accounts", name)
