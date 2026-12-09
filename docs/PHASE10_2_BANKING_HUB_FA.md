# Phase 10.2 — Banking Hub

## Scope delivered
- Multi-bank / multi-account registry per company.
- Link each bank account to an active, non-group asset ledger account.
- Store only masked account number and a company-scoped SHA-256 fingerprint; full account number is not persisted.
- CSV statement import (`date,amount,reference`; optional `description,balance`) with duplicate detection and a 5,000-row limit.
- Imported rows are represented both as bank transactions and as existing `BankMovement` records so the existing reconciliation candidate/match workflow remains reusable.
- Company membership and writer-role checks on every endpoint.
- Banking Hub UI at `/banking`.

## API
- `GET /api/v1/companies/{company_id}/banking/accounts`
- `POST /api/v1/companies/{company_id}/banking/accounts`
- `PATCH /api/v1/companies/{company_id}/banking/accounts/{bank_account_id}?is_active=true|false`
- `GET /api/v1/companies/{company_id}/banking/transactions?bank_account_id=&limit=250`
- `POST /api/v1/companies/{company_id}/banking/accounts/{bank_account_id}/import`

## CSV format
Required headers: `date,amount,reference`. Optional: `description,balance`. Dates are ISO `YYYY-MM-DD`; amounts are signed integer units in the company's currency. Positive = credit/deposit; negative = debit/withdrawal. The reference must be stable and unique per bank account.

## Migration
`0012_banking_hub` follows `0011_ocr_document_intelligence`. Run `alembic upgrade head`.

## Important limitations
This phase does **not** claim live bank connectivity. Provider `manual_csv` is the active adapter. Actual live connection requires a bank-specific or authorized Open Banking provider, credential/OAuth model, consent lifecycle, token encryption, webhook/polling strategy, and bank-by-bank certification. No bank password or PIN is requested or stored.

## Validation
Run backend tests with PostgreSQL dependencies installed, apply migration against a disposable database, test import idempotency and tenant isolation, then run Next.js production build. Live reconciliation and bank-provider integration require staging validation.
