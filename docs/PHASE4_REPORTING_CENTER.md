# Phase 4 — Reporting Center

## Delivered

- Company-scoped reporting API under `/api/v1/companies/{company_id}/reports/{report_type}`.
- Reports: `dashboard`, `trial-balance`, `general-ledger`, `profit-loss`, `balance-sheet`, `cash-flow`, and `party-ledger`.
- All report queries validate active company membership and use `journal_entries.status = 'posted'` as the source-of-truth filter.
- Date range filters (`start_date`, `end_date`) are supported. Balance sheet is point-in-time through `end_date`; P&L, trial balance, ledger and cash movement use the selected period.
- General ledger supports account filtering; party ledger supports contact filtering.
- Next.js Reporting Center replaces the previous hard-coded demo preview, loads the active company from the authenticated session, and requests live reports from FastAPI.
- CSV export is available from the currently loaded report.

## API examples

```text
GET /api/v1/companies/{company_id}/reports/dashboard?start_date=2026-01-01&end_date=2026-12-31
GET /api/v1/companies/{company_id}/reports/trial-balance?start_date=2026-01-01&end_date=2026-12-31
GET /api/v1/companies/{company_id}/reports/general-ledger?account_id={account_uuid}
GET /api/v1/companies/{company_id}/reports/profit-loss?start_date=2026-01-01&end_date=2026-12-31
GET /api/v1/companies/{company_id}/reports/balance-sheet?end_date=2026-12-31
GET /api/v1/companies/{company_id}/reports/cash-flow?start_date=2026-01-01&end_date=2026-12-31
GET /api/v1/companies/{company_id}/reports/party-ledger?contact_id={contact_uuid}
```

## Accounting semantics and limitations

- Draft, pending, approved-but-not-posted, rejected and reversed entries are excluded; only `posted` journal entries contribute.
- Balance sheet uses posted history up to the selected end date and includes current retained earnings as cumulative revenue less expense.
- Trial balance is a period-activity report, not a brought-forward opening-balance report.
- Cash flow currently reports direct movements on the company's configured bank and cash accounts. It is not yet a full IAS 7 operating / investing / financing classification or indirect-method statement.
- Party ledger includes posted journal lines carrying a contact dimension. It does not infer a party for lines that were posted without `contact_id`.
- General ledger and party ledger are currently capped at 2,000 rows per request; the response signals truncation. Server-side pagination is a follow-up item.
- CSV export is implemented in the browser. PDF/XLSX export is not included in this phase.
- Amounts returned by the reporting API are in the company's base ledger unit (currently documented as Rial in the UI). No floating-point arithmetic is used for ledger amounts.

## Verification

- Python syntax compilation: passed for the new reporting router and application entry point.
- Existing automated test suite: 11 passed, 8 skipped.
- The 8 skipped tests require a disposable PostgreSQL database configured through `TEST_DATABASE_URL`.
- The environment has no `node_modules`; Next.js TypeScript/build verification could not be run in this session.
- Importing the complete FastAPI app in this environment is blocked because the `psycopg` package is not installed. Install the project dependencies before runtime verification.

## Before production

1. Run migrations and all database-backed tests against disposable PostgreSQL.
2. Run `npm install`, `npm run lint`, and `npm run build` in the frontend environment.
3. Add cursor pagination for large ledgers.
4. Add full cash-flow classification and opening balances for period trial balance.
5. Reconcile balance sheet totals with the approved chart/accounting policy for each fiscal year, especially year-end closing and retained earnings.
6. Add report snapshot/export audit logging if reports are used for official financial statements.
