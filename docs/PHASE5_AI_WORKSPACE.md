# Phase 5 — AI Workspace

## Delivered
- Company-scoped conversations and message history persisted in PostgreSQL.
- Authenticated Chat API backed by the existing local-first provider abstraction and deterministic accounting context.
- Company context built from posted journal entries, active contacts and account balances; draft entries are excluded.
- AI health/status endpoint and workspace capability metadata.
- Allowlisted read-only Agent tools: `financial_summary`, `trial_balance`, `recent_entries`, `party_lookup`.
- Operation proposal persistence with strict payload allowlist for journal draft previews, account validation, balance validation and SHA-256 payload hash.
- Approval/rejection workflow restricted to company owner/admin and bound to the exact payload hash.
- RTL workspace UI with chat, company history, AI status, context cards, tool results and proposal review.

## API
- `GET /api/v1/ai/health`
- `GET /api/v1/companies/{company_id}/ai/workspace`
- `GET|POST /api/v1/companies/{company_id}/ai/conversations`
- `GET /api/v1/companies/{company_id}/ai/conversations/{conversation_id}`
- `POST /api/v1/companies/{company_id}/ai/conversations/{conversation_id}/messages`
- `POST /api/v1/companies/{company_id}/ai/tools`
- `POST /api/v1/companies/{company_id}/ai/conversations/{conversation_id}/proposals`
- `POST /api/v1/companies/{company_id}/ai/proposals/{proposal_id}/review`

## Security boundaries
- Every endpoint requires authenticated user and active company membership.
- Conversation/message/proposal lookups are scoped by `company_id`.
- Only posted journal entries contribute to the financial context.
- Tools are allowlisted and read-only; no arbitrary SQL, shell, HTTP, or unrestricted tool execution.
- Journal draft preview validates company-owned active posting accounts and debit/credit equality.
- Approval is owner/admin-only and checks the immutable payload hash. Approval records a decision but does not execute financial writes in this phase.
- Provider receives only the explicitly constructed company context and user prompt. Cloud providers remain opt-in by configuration.

## Important limitations
- Agent tool calling is deterministic allowlist dispatch, not autonomous multi-step planning.
- The current chat response is text generation over a compact factual company snapshot; full RAG, retrieval citations, streaming, and durable token-level traces are not included.
- Proposal review is implemented, but financial execution is deliberately not wired. Phase 5.1 should connect approved proposals to existing finance domain services with idempotency, fresh re-validation, audit events and transactional outbox semantics.
- Browser build and PostgreSQL integration tests must be run in the target environment.
