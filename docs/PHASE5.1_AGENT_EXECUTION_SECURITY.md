# Phase 5.1 — Agent Execution & Security

## Scope
The AI proposal workflow now executes an approved `journal_draft` through the existing finance service. It creates a draft only; posting/finalization remains in the ordinary accounting approval workflow.

## Execution controls
1. Proposal hash is checked against both the submitted hash and stored payload.
2. Only company owner/admin may approve and execute.
3. Company row is locked while allocating the journal number.
4. Accounts, contacts, fiscal period, dimensions, and journal balance are revalidated by the existing service layer.
5. `operation_id` is the proposal UUID and the journal source is `ai_agent`; repeated approval returns the existing result rather than creating a second entry.
6. `ai_proposal_executed` and `ai_proposal_rejected` events are written to `ledger_audit_events` in the same transaction.
7. All proposal and journal lookups remain scoped by `company_id`.

## Explicit boundaries
- Only `journal_draft` is writable through this phase.
- No AI posting/finalization, invoice creation, payment execution, bank mutation, arbitrary SQL, or unrestricted tool execution is enabled.
- Existing read-only tools, chat history, reports, and financial modules remain in place.

## Migration
Run `python -m alembic upgrade head`. New migration: `0009_ai_agent_execution`, based on `0008_release_workflows`.

## Validation status
Python compilation succeeds. Automated pytest collection is currently blocked in this build environment because the PostgreSQL driver `psycopg` is not installed; PostgreSQL integration tests and the Next.js production build have not been run here. Run the full test suite against a disposable PostgreSQL test database before deployment.
