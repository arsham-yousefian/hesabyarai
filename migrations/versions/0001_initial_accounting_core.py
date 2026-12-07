"""Initial tenant-aware accounting core."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    U = postgresql.UUID(as_uuid=True)
    op.create_table("companies",
        sa.Column("id", U, primary_key=True), sa.Column("name", sa.String(200), nullable=False),
        sa.Column("legal_name", sa.String(250)), sa.Column("national_id", sa.String(20)),
        sa.Column("economic_code", sa.String(30)), sa.Column("currency_code", sa.String(3), server_default="IRR", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_table("users",
        sa.Column("id", U, primary_key=True), sa.Column("email", sa.String(320), unique=True, nullable=False),
        sa.Column("full_name", sa.String(200), nullable=False), sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_table("roles",
        sa.Column("id", U, primary_key=True), sa.Column("company_id", U, nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("company_id", "id", name="uq_roles_company_id_id"),
        sa.UniqueConstraint("company_id", "name", name="uq_roles_company_name"))
    op.create_table("company_members",
        sa.Column("id", U, primary_key=True), sa.Column("company_id", U, nullable=False),
        sa.Column("user_id", U, nullable=False), sa.Column("role_id", U), sa.Column("status", sa.String(20), server_default="active", nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["company_id", "role_id"], ["roles.company_id", "roles.id"]),
        sa.UniqueConstraint("company_id", "user_id", name="uq_company_member"))
    op.create_table("accounts",
        sa.Column("id", U, primary_key=True), sa.Column("company_id", U, nullable=False), sa.Column("parent_id", U),
        sa.Column("code", sa.String(40), nullable=False), sa.Column("name", sa.String(200), nullable=False),
        sa.Column("account_type", sa.String(20), nullable=False), sa.Column("normal_balance", sa.String(10), nullable=False),
        sa.Column("level", sa.Integer(), server_default="1", nullable=False),
        sa.Column("is_group", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["company_id", "parent_id"], ["accounts.company_id", "accounts.id"]),
        sa.UniqueConstraint("company_id", "id", name="uq_accounts_company_id_id"),
        sa.UniqueConstraint("company_id", "code", name="uq_accounts_company_code"),
        sa.CheckConstraint("account_type IN ('asset','liability','equity','revenue','expense')", name="ck_accounts_type"),
        sa.CheckConstraint("normal_balance IN ('debit','credit')", name="ck_accounts_normal_balance"),
        sa.CheckConstraint("level >= 1", name="ck_accounts_level_positive"))
    op.create_index("ix_accounts_company_active", "accounts", ["company_id", "is_active"])
    op.create_table("fiscal_periods",
        sa.Column("id", U, primary_key=True), sa.Column("company_id", U, nullable=False),
        sa.Column("name", sa.String(100), nullable=False), sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False), sa.Column("status", sa.String(10), server_default="open", nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("company_id", "id", name="uq_fiscal_periods_company_id_id"),
        sa.UniqueConstraint("company_id", "name", name="uq_fiscal_periods_company_name"),
        sa.CheckConstraint("end_date >= start_date", name="ck_fiscal_period_dates"),
        sa.CheckConstraint("status IN ('open','closed')", name="ck_fiscal_period_status"))
    op.create_table("contacts",
        sa.Column("id", U, primary_key=True), sa.Column("company_id", U, nullable=False),
        sa.Column("name", sa.String(200), nullable=False), sa.Column("contact_type", sa.String(20), server_default="other", nullable=False),
        sa.Column("national_id", sa.String(20)), sa.Column("phone", sa.String(30)), sa.Column("email", sa.String(320)),
        sa.Column("address", sa.Text()), sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("company_id", "id", name="uq_contacts_company_id_id"),
        sa.CheckConstraint("contact_type IN ('customer','supplier','both','other')", name="ck_contacts_type"))
    op.create_index("ix_contacts_company_name", "contacts", ["company_id", "name"])
    op.create_table("journal_entries",
        sa.Column("id", U, primary_key=True), sa.Column("company_id", U, nullable=False),
        sa.Column("fiscal_period_id", U, nullable=False), sa.Column("entry_number", sa.BigInteger(), nullable=False),
        sa.Column("entry_date", sa.Date(), nullable=False), sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), server_default="draft", nullable=False), sa.Column("source_type", sa.String(40)),
        sa.Column("source_id", U), sa.Column("created_by", U, nullable=False), sa.Column("approved_by", U),
        sa.Column("posted_at", sa.DateTime(timezone=True)), sa.Column("reversal_of_id", U),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["company_id", "fiscal_period_id"], ["fiscal_periods.company_id", "fiscal_periods.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]), sa.ForeignKeyConstraint(["approved_by"], ["users.id"]),
        sa.ForeignKeyConstraint(["company_id", "reversal_of_id"], ["journal_entries.company_id", "journal_entries.id"]),
        sa.UniqueConstraint("company_id", "id", name="uq_journal_entries_company_id_id"),
        sa.UniqueConstraint("company_id", "entry_number", name="uq_journal_entries_company_number"),
        sa.CheckConstraint("status IN ('draft','pending_approval','approved','posted','reversed','rejected')", name="ck_journal_entries_status"),
        sa.CheckConstraint("entry_number > 0", name="ck_journal_entries_number_positive"))
    op.create_index("ix_journal_entries_company_date", "journal_entries", ["company_id", "entry_date"])
    op.create_table("journal_lines",
        sa.Column("id", U, primary_key=True), sa.Column("company_id", U, nullable=False),
        sa.Column("journal_entry_id", U, nullable=False), sa.Column("account_id", U, nullable=False),
        sa.Column("contact_id", U), sa.Column("line_number", sa.Integer(), nullable=False),
        sa.Column("description", sa.Text()), sa.Column("debit", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("credit", sa.BigInteger(), server_default="0", nullable=False),
        sa.ForeignKeyConstraint(["company_id", "journal_entry_id"], ["journal_entries.company_id", "journal_entries.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["company_id", "account_id"], ["accounts.company_id", "accounts.id"]),
        sa.ForeignKeyConstraint(["company_id", "contact_id"], ["contacts.company_id", "contacts.id"]),
        sa.CheckConstraint("debit >= 0 AND credit >= 0", name="ck_journal_lines_nonnegative"),
        sa.CheckConstraint("(debit > 0 AND credit = 0) OR (credit > 0 AND debit = 0)", name="ck_journal_lines_one_side_only"),
        sa.CheckConstraint("line_number > 0", name="ck_journal_lines_number_positive"),
        sa.UniqueConstraint("journal_entry_id", "line_number", name="uq_journal_line_number"))
    op.create_index("ix_journal_lines_company_account", "journal_lines", ["company_id", "account_id"])
    op.create_index("ix_journal_lines_company_contact", "journal_lines", ["company_id", "contact_id"])

    # Deferred trigger validates the final transaction state at COMMIT.
    op.execute("""
    CREATE FUNCTION hesabyar_assert_posted_entry_balanced() RETURNS trigger AS $$
    DECLARE eid uuid; st text; n integer; d numeric; c numeric;
    BEGIN
      IF TG_TABLE_NAME = 'journal_entries' THEN eid := NEW.id;
      ELSE eid := COALESCE(NEW.journal_entry_id, OLD.journal_entry_id); END IF;
      SELECT status INTO st FROM journal_entries WHERE id = eid;
      IF st = 'posted' THEN
        SELECT COUNT(*), COALESCE(SUM(debit),0), COALESCE(SUM(credit),0)
          INTO n,d,c FROM journal_lines WHERE journal_entry_id = eid;
        IF n < 2 OR d <= 0 OR d <> c THEN
          RAISE EXCEPTION 'Posted journal entry % unbalanced: lines %, debit %, credit %', eid,n,d,c
            USING ERRCODE = '23514';
        END IF;
      END IF;
      RETURN NULL;
    END; $$ LANGUAGE plpgsql;
    """)
    op.execute("""
    CREATE CONSTRAINT TRIGGER trg_journal_entry_balance AFTER INSERT OR UPDATE ON journal_entries
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION hesabyar_assert_posted_entry_balanced();
    """)
    op.execute("""
    CREATE CONSTRAINT TRIGGER trg_journal_line_balance AFTER INSERT OR UPDATE OR DELETE ON journal_lines
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION hesabyar_assert_posted_entry_balanced();
    """)
    op.execute("""
    CREATE FUNCTION hesabyar_prevent_posted_entry_mutation() RETURNS trigger AS $$
    DECLARE eid uuid; st text;
    BEGIN
      IF TG_TABLE_NAME = 'journal_entries' THEN
        IF TG_OP = 'DELETE' THEN
          IF OLD.status = 'posted' THEN
            RAISE EXCEPTION 'Posted journal entry is immutable' USING ERRCODE = '23514';
          END IF;
          RETURN OLD;
        END IF;
        IF OLD.status = 'posted' AND (
          NEW.description IS DISTINCT FROM OLD.description OR
          NEW.entry_date IS DISTINCT FROM OLD.entry_date OR
          NEW.fiscal_period_id IS DISTINCT FROM OLD.fiscal_period_id OR
          NEW.entry_number IS DISTINCT FROM OLD.entry_number OR
          NEW.company_id IS DISTINCT FROM OLD.company_id OR
          NEW.status IS DISTINCT FROM OLD.status OR
          NEW.created_by IS DISTINCT FROM OLD.created_by OR
          NEW.approved_by IS DISTINCT FROM OLD.approved_by OR
          NEW.reversal_of_id IS DISTINCT FROM OLD.reversal_of_id
        ) THEN
          RAISE EXCEPTION 'Posted journal entry is immutable' USING ERRCODE = '23514';
        END IF;
        RETURN NEW;
      END IF;

      IF TG_OP = 'DELETE' THEN eid := OLD.journal_entry_id;
      ELSE eid := NEW.journal_entry_id; END IF;
      SELECT status INTO st FROM journal_entries WHERE id = eid;
      IF st = 'posted' THEN
        RAISE EXCEPTION 'Posted journal lines are immutable' USING ERRCODE = '23514';
      END IF;
      IF TG_OP = 'DELETE' THEN RETURN OLD; ELSE RETURN NEW; END IF;
    END; $$ LANGUAGE plpgsql;
    """)
    op.execute("CREATE TRIGGER trg_journal_entry_immutable BEFORE UPDATE OR DELETE ON journal_entries FOR EACH ROW EXECUTE FUNCTION hesabyar_prevent_posted_entry_mutation()")
    op.execute("CREATE TRIGGER trg_journal_line_immutable BEFORE INSERT OR UPDATE OR DELETE ON journal_lines FOR EACH ROW EXECUTE FUNCTION hesabyar_prevent_posted_entry_mutation()")

def downgrade():
    op.execute("DROP TRIGGER IF EXISTS trg_journal_line_immutable ON journal_lines")
    op.execute("DROP TRIGGER IF EXISTS trg_journal_entry_immutable ON journal_entries")
    op.execute("DROP TRIGGER IF EXISTS trg_journal_line_balance ON journal_lines")
    op.execute("DROP TRIGGER IF EXISTS trg_journal_entry_balance ON journal_entries")
    op.execute("DROP FUNCTION IF EXISTS hesabyar_prevent_posted_entry_mutation()")
    op.execute("DROP FUNCTION IF EXISTS hesabyar_assert_posted_entry_balanced()")
    for t in ["journal_lines","journal_entries","contacts","fiscal_periods","accounts","company_members","roles","users","companies"]:
        op.drop_table(t)
