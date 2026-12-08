"""Persist invoices, settlements and imported bank movements."""

from alembic import op

revision = "0004_finance_workflows"
down_revision = "0003_chart_defaults"
branch_labels = None
depends_on = None


def upgrade():
    op.create_unique_constraint("uq_journal_lines_company_id_id", "journal_lines", ["company_id", "id"])
    op.execute("""
        CREATE TABLE finance_invoices (
            id uuid PRIMARY KEY,
            company_id uuid NOT NULL REFERENCES companies(id),
            direction varchar(10) NOT NULL CHECK (direction IN ('sale', 'purchase')),
            number varchar(40) NOT NULL,
            contact_id uuid NOT NULL,
            issued_on date NOT NULL,
            due_date date NOT NULL,
            description varchar(400) NOT NULL,
            amount bigint NOT NULL,
            tax bigint NOT NULL,
            tax_rate numeric(7,4) NOT NULL,
            discount bigint NOT NULL,
            created_by uuid NOT NULL REFERENCES users(id),
            journal_id uuid UNIQUE,
            UNIQUE (company_id, id),
            UNIQUE (company_id, direction, number),
            FOREIGN KEY (company_id, contact_id) REFERENCES contacts(company_id, id),
            FOREIGN KEY (company_id, journal_id) REFERENCES journal_entries(company_id, id),
            CHECK (amount > 0 AND tax >= 0 AND due_date >= issued_on)
        )
    """)
    op.execute("""
        CREATE TABLE finance_invoice_lines (
            company_id uuid NOT NULL,
            invoice_id uuid NOT NULL,
            position integer NOT NULL,
            title varchar(200) NOT NULL,
            quantity numeric(18,6) NOT NULL,
            price bigint NOT NULL,
            discount bigint NOT NULL,
            net bigint NOT NULL,
            account_id uuid NOT NULL,
            PRIMARY KEY (invoice_id, position),
            FOREIGN KEY (company_id, invoice_id) REFERENCES finance_invoices(company_id, id),
            FOREIGN KEY (company_id, account_id) REFERENCES accounts(company_id, id),
            CHECK (position > 0 AND quantity > 0 AND price >= 0 AND discount >= 0 AND net >= 0)
        )
    """)
    op.execute("""
        CREATE TABLE finance_payments (
            id uuid PRIMARY KEY,
            company_id uuid NOT NULL,
            invoice_id uuid NOT NULL,
            journal_id uuid NOT NULL UNIQUE,
            account_id uuid NOT NULL,
            booked_on date NOT NULL,
            amount bigint NOT NULL CHECK (amount > 0),
            reference varchar(80) NOT NULL,
            FOREIGN KEY (company_id, invoice_id) REFERENCES finance_invoices(company_id, id),
            FOREIGN KEY (company_id, journal_id) REFERENCES journal_entries(company_id, id),
            FOREIGN KEY (company_id, account_id) REFERENCES accounts(company_id, id)
        )
    """)
    op.execute("CREATE INDEX ix_finance_payments_invoice ON finance_payments (company_id, invoice_id)")
    op.execute("""
        CREATE TABLE finance_bank_movements (
            id uuid PRIMARY KEY,
            company_id uuid NOT NULL,
            account_id uuid NOT NULL,
            booked_on date NOT NULL,
            reference varchar(80) NOT NULL,
            amount bigint NOT NULL CHECK (amount <> 0),
            created_by uuid NOT NULL REFERENCES users(id),
            line_id uuid UNIQUE,
            FOREIGN KEY (company_id, line_id) REFERENCES journal_lines(company_id, id),
            UNIQUE (company_id, account_id, reference),
            FOREIGN KEY (company_id, account_id) REFERENCES accounts(company_id, id)
        )
    """)


def downgrade():
    for table in ("finance_bank_movements", "finance_payments", "finance_invoice_lines", "finance_invoices"):
        op.drop_table(table)
    op.drop_constraint("uq_journal_lines_company_id_id", "journal_lines", type_="unique")
