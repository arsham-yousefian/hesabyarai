# Phase 3.1 — Complete Financial UI

## Scope delivered

This phase continues from `hesabyar-ai-phase3-financial-api.zip` and completes the main financial workspace at `/finance`.

### Frontend

- People: create customer/supplier/both/other records with contact and identity details.
- Chart of accounts: create accounts, edit names, activate/deactivate accounts, and assign default operational accounts. The base chart can be seeded from the existing chart template.
- Journal documents: multi-line debit/credit rows, optional contact per row, live totals, balance difference, and a disabled submit action until the document is balanced. The UI creates and posts the document through the financial API.
- Sales and purchases: invoice header, customer/supplier selector, multiple lines, item account selector, quantity, unit price, line/header discounts, tax rate, preview total, and posting.
- Receipts/payments: posted open-invoice selector, maximum collectible/payable balance, remaining-balance preview, and posted receipt/payment history.
- Banking: CSV import, matched/unmatched filter, candidate lookup, and explicit match action.
- Reports: posted-ledger trial-balance summary, account balances, total debit/credit, net income, and optional date filters.

All financial write operations continue to use the FastAPI services. The browser preview is advisory; the server remains authoritative for invoice totals, posting validation, and remaining invoice balance.

## Backend changes

- Added `app/schemas/financial.py` with strict balanced multi-line journal payload validation.
- Added `GET /api/v1/companies/{company_id}/finance/banking/{movement_id}/candidates`.
- Added `GET /api/v1/companies/{company_id}/finance/reports/summary`.
- Invoice list responses now include `contact_name` and `remaining`.
- Bank matching now locks the company and movement rows and rejects a second match.
- CSV import validates row content and limits each import to 1,000 movements.
- Existing chart-of-accounts endpoints are used for account CRUD and default assignments; no duplicate chart API was introduced.

## Test coverage

- `tests/test_financial_ui_contracts.py`: balanced journal payloads, rejection of unbalanced/invalid rows, invoice discount and tax calculations.
- `tests/test_financial_workflow.py`: service-level customer → sales invoice → receipt → posted-ledger report scenario.
- Current environment result: **11 passed, 8 skipped**.
- The 8 skipped tests require a disposable PostgreSQL database configured through `TEST_DATABASE_URL`. In particular, the full database-backed financial workflow test has been added but was not executed in this environment.
- `python -m py_compile` is used for backend syntax validation.
- `npm install` timed out and no frontend dependencies are present in this runtime. A real Next.js build and full TypeScript check therefore remain unverified. A syntax/type-check attempt was blocked by missing React/Next dependencies.

## Manual verification sequence

1. Apply migrations to a disposable PostgreSQL database and start FastAPI and Next.js.
2. Register/login, create a company, select it, and seed the chart of accounts.
3. Create a customer and verify it appears in the people list.
4. Create a sales invoice using a revenue account and post it.
5. Record a partial receipt to bank or cash and verify the invoice's remaining balance decreases.
6. Open Reports and verify the receivable balance, cash/bank balance, revenue balance, and trial balance equality.
7. Import a bank statement row with the matching date/account/signed amount and verify the candidate appears and can be matched once.
8. Confirm the same bank movement cannot be matched twice and a viewer role cannot write financial data.

## Known limitations / production gates

- The end-to-end PostgreSQL workflow has not been run here; the test is present and awaits `TEST_DATABASE_URL`.
- The Next.js production build has not been verified because dependency installation timed out.
- Tax is a configurable preview/ledger amount; production tax compliance still requires validated Iranian tax rules, fiscal configuration, and accountant review.
- No draft editing/deletion, reversal workflow UI, payment allocation across multiple invoices, bank file-format adapters beyond the documented CSV, or report export is included in this phase.
- This phase is not a production-readiness certification. Before production, run PostgreSQL migrations and full integration tests, frontend build, role/tenant security tests, CSRF review, backup/restore test, and accounting acceptance tests.
