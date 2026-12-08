# Phase 3 — Financial API Integration

All endpoints are scoped to `/api/v1/companies/{company_id}/finance` and require the authenticated session cookie or Bearer token. Membership and role checks are performed server-side for every request. Writes are allowed to owner/admin/accountant; reads require an active company membership.

## Implemented endpoints

| Module | Method | Endpoint | Purpose |
|---|---|---|---|
| People | GET/POST | `/people` | List and create contacts |
| People | PATCH | `/people/{person_id}` | Update a contact |
| Chart | GET | `/chart` | Read company accounts and default-account mapping |
| Accounting | GET/POST | `/documents` | List and create journal drafts |
| Accounting | POST | `/documents/{entry_id}/post` | Validate and post a balanced journal |
| Sales/Purchases | GET | `/invoices?direction=sale\|purchase` | List invoices |
| Sales/Purchases | POST | `/invoices/{direction}` | Create invoice draft |
| Sales/Purchases | POST | `/invoices/{invoice_id}/post` | Post invoice to journal |
| Receivables | GET/POST | `/payments` | List and register invoice settlement |
| Expenses/Income | POST | `/expenses` or `/income` | Create and post cash/bank transaction |
| Banking | GET | `/banking` | List imported statement movements |
| Banking | POST | `/banking/import` | Import CSV (`date,amount,reference`) |
| Banking | POST | `/banking/{movement_id}/match` | Match movement to an eligible journal line |

## Accounting behavior

- Financial writes call the existing deterministic `app.services.finance` domain services.
- Amounts are integer rial values; invoice quantities/rates use Decimal.
- Invoice posting and settlement create posted journal entries using the company's configured default accounts.
- Journal drafts remain drafts until the explicit post endpoint validates and finalizes them.
- Bank reconciliation accepts only candidates returned by `finance.bank_candidates`, which validates the matching criteria.
- Every lookup and write is scoped by `company_id`; related account/contact references are validated by the domain service or composite database foreign keys.

## Next.js integration

- `/finance` is the consolidated financial workspace.
- Existing routes (`/people`, `/accounting`, `/sales`, `/purchases`, `/receivables`, `/expenses`, `/income`, `/banking`) now route into the corresponding module.
- Next.js rewrites `/api/v1/*` to `FASTAPI_INTERNAL_URL` (defaults to `http://127.0.0.1:8000` in development), preserving the HttpOnly session cookie.

## Required before production

This phase exposes and wires the API surface, but the consolidated Next.js screen currently provides create forms for People, Expenses, Income and CSV Banking import. The remaining forms (chart account creation, multi-line journal entry, invoices and payment registration) need their dedicated UI forms. Integration tests against a disposable PostgreSQL database, API rate limiting, CSRF verification for cookie-authenticated writes, and full frontend production build are still required. Do not treat skipped database tests as passed.
