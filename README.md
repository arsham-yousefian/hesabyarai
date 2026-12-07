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


## Identity and company APIs (v0.2)

### Security
- Passwords are hashed with Argon2id through Argon2id (`argon2-cffi`); raw passwords are never returned.
- JWT access tokens expire after `ACCESS_TOKEN_EXPIRE_MINUTES` (default 30).
- Set a strong random `JWT_SECRET_KEY` in `.env` before any shared or production deployment.
- Company creation and membership operations require a Bearer access token.
- A company creator receives the `owner` role and an active membership in the same DB transaction.
- Only company `owner` and `admin` can add members. `admin` cannot create another admin or owner.
- Invited users must already have registered accounts; email invitation delivery is not implemented yet.

### Endpoints
| Method | Path | Purpose | Auth |
|---|---|---|---|
| POST | `/api/v1/auth/register` | Register a user and return an access token | Public |
| POST | `/api/v1/auth/login` | Login and return an access token | Public |
| GET | `/api/v1/auth/me` | Current user profile | Bearer |
| POST | `/api/v1/companies` | Create company + owner role + owner membership | Bearer |
| GET | `/api/v1/companies` | List companies for current user | Bearer |
| POST | `/api/v1/companies/{company_id}/members` | Add an existing user to company | Bearer + owner/admin |
| GET | `/api/v1/companies/{company_id}/members` | List company members | Active member |

### Example flow
1. Register `POST /api/v1/auth/register` with `email`, `full_name`, `password` (minimum 12 characters).
2. Copy `token.access_token` from the response.
3. Send `Authorization: Bearer <token>` to `POST /api/v1/companies`.
4. Register another user, then add that user with `POST /api/v1/companies/{id}/members`, e.g. `{"email":"staff@example.com","role":"accountant"}`.

Apply the new migration after upgrading the package:
```powershell
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload
```

OpenAPI UI: http://127.0.0.1:8000/docs

### Current scope limits
- This is a first-party API foundation, not a complete identity platform.
- No email verification, password reset, refresh-token rotation, MFA, invite links, audit trail or rate limiting yet.
- For production, add those controls, enforce HTTPS, store JWT secret in a secret manager, and review authorization policy.
- Membership endpoint only accepts an already registered user; invitation email workflow is a separate next task.
