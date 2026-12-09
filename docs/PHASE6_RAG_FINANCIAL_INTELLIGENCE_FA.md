# Phase 6 — RAG & Financial Intelligence (v0.6.0)

## Scope
This release adds a company-isolated document knowledge base, traceable lexical retrieval, posted-ledger monthly trends, and deterministic anomaly flags. Existing finance, reporting, AI workspace, and Phase 5.1 approval workflows remain in place.

## Endpoints
All routes are under `/api/v1/companies/{company_id}/intelligence`.

- `POST /documents`: ingest extracted text from a company document. Roles: owner, admin, accountant. Input: `title`, `content`, optional `source_type`, `source_ref`, `metadata`.
- `GET /documents`: list indexed documents for the selected company.
- `POST /search?query=...&limit=8`: retrieve matching chunks. Results include `citation_id`, document title, source reference, chunk index, and excerpt.
- `GET /trends?months=12`: monthly revenue, expense, and net profit calculated from posted journal lines only.
- `GET /anomalies?months=12`: expense-spike rules and unmatched bank movement warnings.

## Retrieval behavior
Documents are normalized and split into overlapping text chunks. Duplicate content in the same company is rejected by SHA-256 content hash. Search uses company-scoped PostgreSQL `ILIKE` term matching and ranks by term frequency. Each result returns a stable document/chunk citation reference. This release does not yet provide semantic embeddings/vector search or automatic PDF/DOCX extraction; callers must submit extracted text.

## Financial analysis
All monetary aggregation uses the posted ledger. Trends are monthly aggregates, not forecasts. Expense-spike flags require at least four non-zero historical months and use a median/MAD threshold. Unmatched bank movements are surfaced as review items; they are not automatically classified as accounting errors or fraud.

## Security
Every endpoint checks company membership. Document ingestion requires owner/admin/accountant. Both document and chunk tables carry `company_id`; chunk-to-document references enforce the same tenant key at the database level. Search and analysis filter by the requested company.

## Upgrade
Back up the database, then run:
`python -m alembic upgrade head`

## Known limitations
- No vector embeddings or semantic search yet.
- No automatic OCR/PDF/DOCX parsing; submit extracted text.
- No AI-generated narrative over retrieved chunks in this release; citations are returned as structured evidence.
- Anomaly detection is deterministic rule-based triage, not fraud detection.
- PostgreSQL integration tests and frontend build must be run in the target environment before production deployment.
