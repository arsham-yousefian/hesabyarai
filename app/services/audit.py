"""Transactional audit of business records; secrets and AI message bodies are excluded."""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID
from sqlalchemy import event, inspect
from sqlalchemy.orm import Session
from app.models.ledger_control import AuditEvent

TABLES = {
    "companies",
    "accounts",
    "account_defaults",
    "fiscal_periods",
    "contacts",
    "journal_entries",
    "journal_lines",
    "finance_invoices",
    "finance_invoice_lines",
    "finance_payments",
    "finance_bank_movements",
    "company_members",
    "roles",
    "ledger_dimensions",
    "ledger_period_snapshots",
}


def plain(v):
    if isinstance(v, (UUID, Decimal)):
        return str(v)
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    return v


def record(db, company_id, actor, action, entity, entity_id, details=None):
    db.add(
        AuditEvent(
            company_id=company_id,
            actor_id=actor,
            action=action,
            entity=entity,
            entity_id=str(entity_id),
            details=details or {},
        )
    )


@event.listens_for(Session, "before_flush")
def capture(db, flush_context, instances):
    pending = []
    for action, objects in [
        ("create", db.new),
        ("update", db.dirty),
        ("delete", db.deleted),
    ]:
        for obj in list(objects):
            state = inspect(obj)
            table = state.mapper.local_table.name
            if table not in TABLES or (
                action == "update"
                and not db.is_modified(obj, include_collections=False)
            ):
                continue
            data = {}
            before = {}
            for col in state.mapper.column_attrs:
                value = getattr(obj, col.key, None)
                data[col.key] = plain(value)
                hist = state.attrs[col.key].history
                if hist.has_changes():
                    before[col.key] = plain(hist.deleted[0]) if hist.deleted else None
            company = getattr(obj, "company_id", None) or (
                getattr(obj, "id", None) if table == "companies" else None
            )
            pending.append(
                (
                    obj,
                    company,
                    action,
                    table,
                    data,
                    before,
                    db.info.get("audit_actor") or getattr(obj, "created_by", None),
                )
            )
    db.info.setdefault("audit_pending", []).extend(pending)


@event.listens_for(Session, "after_flush_postexec")
def persist(db, flush_context):
    for obj, company, action, table, data, before, actor in db.info.pop(
        "audit_pending", []
    ):
        company = (
            company
            or getattr(obj, "company_id", None)
            or (getattr(obj, "id", None) if table == "companies" else None)
        )
        if company is None:
            continue
        pk = inspect(obj).identity or (getattr(obj, "id", None),)
        # Fill generated IDs only after the business row has been flushed.
        for key in data:
            data[key] = plain(getattr(obj, key, None))
        record(
            db,
            company,
            actor,
            action,
            table,
            ":".join(str(x) for x in pk),
            {
                "before": before,
                "after": data,
                "reason": db.info.get("audit_reason", ""),
            },
        )


@event.listens_for(Session, "after_rollback")
def clear(db):
    db.info.pop("audit_pending", None)
