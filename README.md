# Hesabyar AI — Backend foundation

First backend slice for the accounting core: FastAPI, SQLAlchemy 2.0, PostgreSQL and Alembic.

## Included
- Tenant-aware companies, users, roles and company memberships
- Chart of accounts, fiscal periods and contacts
- Double-entry journal entries and journal lines
- Composite foreign keys preventing cross-company references
- PostgreSQL checks for account types and valid debit/credit lines
- Deferred PostgreSQL constraint triggers: posted entries require at least two lines and equal debit/credit totals
- Database immutability for posted entries and lines
- Accounting service validation and PostgreSQL integration tests

## Windows PowerShell setup

```powershell
py -3.11 -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
Copy-Item .env.example .env
docker compose up -d db
alembic upgrade head
uvicorn app.main:app --reload
```

Health endpoint: http://127.0.0.1:8000/health

## Tests

Use a separate disposable PostgreSQL test database; never use production data.

```powershell
createdb -h localhost -U hesabyar hesabyar_test
$env:TEST_DATABASE_URL="postgresql+psycopg://hesabyar:hesabyar@localhost:5432/hesabyar_test"
$env:DATABASE_URL=$env:TEST_DATABASE_URL
alembic upgrade head
pytest -q
```

Tests skip when `TEST_DATABASE_URL` is unset. The test database must be migrated first. The suite also checks deferred balance enforcement and immutability of posted entries; these are PostgreSQL-specific tests.

## Accounting safety notes
- Call `post_entry()` inside a transaction, e.g. `with SessionLocal.begin() as session: ...`.
- PostgreSQL deferred triggers validate the final state at COMMIT, including writes bypassing the service.
- Posted entries and their lines are immutable; corrections require reversal and a replacement entry.
- Every application query must still be scoped to the authenticated company. Composite FKs do not replace authorization.
- Amounts are integer Rial; future quantities and fractional measures should use `NUMERIC`, never FLOAT.
- This is the first core migration, not a complete production system. Authentication, enforced permissions, audit logs, concurrent document numbering, closing workflow, tax rules and sales/purchase/banking modules remain future work.


## Migration verification status

The migration has been syntax-compiled and Alembic offline SQL generation has succeeded. A live PostgreSQL server was not available in the build environment, so `alembic upgrade head` against a running server and the PostgreSQL integration tests still need to be executed in your local Docker environment. Do not treat offline SQL generation as a substitute for applying the migration to PostgreSQL.
