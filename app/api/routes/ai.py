import hashlib
import json
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.providers import ProviderError, get_provider
from app.api.deps import get_current_user, get_db
from app.api.routes.financial import access
from app.core.config import settings
from app.models.accounting import Contact, JournalEntry
from app.models.ai_workspace import AIConversation, AIOperationProposal
from app.models.identity import User, Company
from app.models.ledger_control import AuditEvent
from app.schemas.financial import JournalIn, JournalLineIn
from app.services import ai_workspace as service
from app.services import finance
from app.services.finance import Posting

Db = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]

router = APIRouter(prefix="/api/v1", tags=["AI Workspace"])


class ConversationIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(default="گفت‌وگوی جدید", min_length=1, max_length=180)


class ChatIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    message: str = Field(min_length=1, max_length=8000)


class ProposalLine(JournalLineIn):
    model_config = ConfigDict(extra="forbid")
    debit: int = Field(default=0, strict=True, ge=0, le=9_000_000_000_000_000)
    credit: int = Field(default=0, strict=True, ge=0, le=9_000_000_000_000_000)


class ProposalPayload(JournalIn):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    lines: list[ProposalLine] = Field(min_length=2, max_length=200)


class ProposalIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    operation_type: str = Field(pattern="^journal_draft$")
    title: str = Field(min_length=1, max_length=180)
    payload: ProposalPayload


class ReviewIn(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    payload_hash: str = Field(pattern="^[0-9a-f]{64}$")


class ToolIn(BaseModel):
    tool: str = Field(
        pattern="^(financial_summary|trial_balance|recent_entries|party_lookup)$"
    )
    arguments: dict = Field(default_factory=dict)

    @field_validator("arguments")
    @classmethod
    def validate_size(cls, value):
        if len(json.dumps(value, ensure_ascii=False)) > 4000:
            raise ValueError("پارامترهای ابزار بیش از اندازه بزرگ است.")
        return value


def _context(db, company_id):
    return service.company_context(db, company_id)


@router.get("/ai/health")
def ai_health():
    if not settings.ai_enabled:
        return {
            "available": False,
            "enabled": False,
            "provider": settings.ai_provider,
            "model": settings.ai_model,
            "deployment": "local",
            "error": "هوش مصنوعی در تنظیمات غیرفعال است.",
        }
    try:
        result = get_provider().health()
    except ProviderError as exc:
        result = {"available": False, "error": str(exc)}
    return {
        **result,
        "enabled": True,
        "deployment": "local"
        if settings.ai_provider.casefold() == "ollama"
        else "configured-provider",
        "mode": "safe",
        "tools": [
            "financial_summary",
            "trial_balance",
            "recent_entries",
            "party_lookup",
        ],
    }


@router.get("/companies/{company_id}/ai/workspace")
def workspace(company_id: UUID, db: Db, user: CurrentUser):
    role = access(db, company_id, user)
    _, summary = _context(db, company_id)
    return {
        "company_id": str(company_id),
        "role": role,
        "context": summary,
        "ai": ai_health(),
        "capabilities": {
            "chat": True,
            "history": True,
            "proposal_preview": role in {"owner", "admin", "accountant"},
            "approval": role in {"owner", "admin"},
            "financial_write_execution": role in {"owner", "admin"},
        },
    }


@router.get("/companies/{company_id}/ai/conversations")
def list_conversations(company_id: UUID, db: Db, user: CurrentUser):
    access(db, company_id, user)
    rows = db.scalars(
        select(AIConversation)
        .where(AIConversation.company_id == company_id)
        .order_by(AIConversation.updated_at.desc(), AIConversation.id)
        .limit(100)
    ).all()
    return [
        {
            "id": str(x.id),
            "title": x.title,
            "created_at": x.created_at,
            "updated_at": x.updated_at,
        }
        for x in rows
    ]


@router.post("/companies/{company_id}/ai/conversations", status_code=201)
def create_conversation(
    company_id: UUID, payload: ConversationIn, db: Db, user: CurrentUser
):
    access(db, company_id, user)
    row = AIConversation(company_id=company_id, created_by=user.id, title=payload.title)
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": str(row.id), "title": row.title}


def _proposal_out(proposal):
    return {
        "id": str(proposal.id),
        "operation_type": proposal.operation_type,
        "title": proposal.title,
        "payload": proposal.payload,
        "payload_hash": proposal.payload_hash,
        "status": proposal.status,
        "created_at": proposal.created_at,
        "executed_by": str(proposal.executed_by) if proposal.executed_by else None,
        "executed_at": proposal.executed_at,
        "execution_result": proposal.execution_result,
    }


@router.get("/companies/{company_id}/ai/conversations/{conversation_id}")
def conversation_detail(
    company_id: UUID, conversation_id: UUID, db: Db, user: CurrentUser
):
    access(db, company_id, user)
    row = service.conversation(db, company_id, conversation_id)
    messages = service.message_rows(db, company_id, conversation_id)
    proposals = db.scalars(
        select(AIOperationProposal)
        .where(
            AIOperationProposal.company_id == company_id,
            AIOperationProposal.conversation_id == conversation_id,
        )
        .order_by(AIOperationProposal.created_at.desc())
    ).all()
    return {
        "id": str(row.id),
        "title": row.title,
        "messages": [
            {
                "id": str(m.id),
                "role": m.role,
                "content": m.content,
                "metadata": m.metadata_json,
                "created_at": m.created_at,
            }
            for m in messages
        ],
        "proposals": [_proposal_out(p) for p in proposals],
    }


@router.post(
    "/companies/{company_id}/ai/conversations/{conversation_id}/messages",
    status_code=201,
)
def send_message(
    company_id: UUID, conversation_id: UUID, payload: ChatIn, db: Db, user: CurrentUser
):
    access(db, company_id, user)
    # Serialize concurrent turns so each sees the previous completed answer.
    conv = service.conversation(db, company_id, conversation_id, lock=True)
    user_message, assistant, facts = service.respond(
        db, company_id, conv, payload.message
    )
    db.commit()
    return {
        "user_message": {
            "id": str(user_message.id),
            "role": "user",
            "content": user_message.content,
        },
        "assistant_message": {
            "id": str(assistant.id),
            "role": "assistant",
            "content": assistant.content,
            "metadata": assistant.metadata_json,
        },
        "mode": assistant.metadata_json["mode"],
        "context_summary": facts,
    }


@router.post("/companies/{company_id}/ai/tools")
def run_tool(company_id: UUID, payload: ToolIn, db: Db, user: CurrentUser):
    access(db, company_id, user)
    if payload.tool == "financial_summary":
        _, result = _context(db, company_id)
    elif payload.tool == "trial_balance":
        rows = finance.report_balances(db, company_id)
        result = [
            {
                "account_id": str(r.id),
                "code": r.code,
                "name": r.name,
                "debit": int(r.debit or 0),
                "credit": int(r.credit or 0),
            }
            for r in rows
        ]
    elif payload.tool == "recent_entries":
        rows = db.scalars(
            select(JournalEntry)
            .where(
                JournalEntry.company_id == company_id, JournalEntry.status == "posted"
            )
            .order_by(JournalEntry.entry_date.desc(), JournalEntry.entry_number.desc())
            .limit(20)
        ).all()
        result = [
            {
                "id": str(r.id),
                "number": r.entry_number,
                "date": r.entry_date,
                "description": r.description,
            }
            for r in rows
        ]
    else:
        name = payload.arguments.get("name")
        if not isinstance(name, str) or not name.strip():
            raise HTTPException(422, "نام طرف حساب را در arguments.name وارد کنید.")
        rows = db.scalars(
            select(Contact)
            .where(
                Contact.company_id == company_id,
                Contact.is_active.is_(True),
                Contact.name.icontains(name.strip()[:80], autoescape=True),
            )
            .order_by(Contact.name)
            .limit(20)
        ).all()
        result = [
            {"id": str(r.id), "name": r.name, "type": r.contact_type} for r in rows
        ]
    return {"tool": payload.tool, "result": result}


@router.post(
    "/companies/{company_id}/ai/conversations/{conversation_id}/proposals",
    status_code=201,
)
def create_proposal(
    company_id: UUID,
    conversation_id: UUID,
    payload: ProposalIn,
    db: Db,
    user: CurrentUser,
):
    access(db, company_id, user, write=True)
    service.conversation(db, company_id, conversation_id)
    try:
        service.validate_proposal_accounts(db, company_id, payload.payload)
    except finance.FinanceError as exc:
        raise HTTPException(422, str(exc)) from exc
    clean = payload.payload.model_dump(mode="json", exclude_none=True)
    digest = hashlib.sha256(
        json.dumps(
            clean, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()
    row = AIOperationProposal(
        company_id=company_id,
        conversation_id=conversation_id,
        created_by=user.id,
        operation_type=payload.operation_type,
        title=payload.title,
        payload=clean,
        payload_hash=digest,
        status="pending",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _proposal_out(row)


@router.post("/companies/{company_id}/ai/proposals/{proposal_id}/review")
def review_proposal(
    company_id: UUID, proposal_id: UUID, payload: ReviewIn, db: Db, user: CurrentUser
):
    role = access(db, company_id, user)
    if role not in {"owner", "admin"}:
        raise HTTPException(
            403, "فقط مالک یا مدیر شرکت می‌تواند پیشنهاد عملیات را تأیید کند."
        )
    row = db.scalar(
        select(AIOperationProposal)
        .where(
            AIOperationProposal.company_id == company_id,
            AIOperationProposal.id == proposal_id,
        )
        .with_for_update()
    )
    if row is None:
        raise HTTPException(404, "پیشنهاد پیدا نشد.")
    # A repeated approval is idempotent: return the already-created draft.
    if row.status == "executed" and payload.decision == "approve":
        if row.payload_hash != payload.payload_hash:
            raise HTTPException(409, "هش پیشنهاد با درخواست تکراری یکسان نیست.")
        return {
            **_proposal_out(row),
            "execution": "already_executed",
            "message": "این پیشنهاد قبلاً اجرا شده و سند پیش‌نویس آن موجود است.",
        }
    if row.status != "pending":
        raise HTTPException(409, "این پیشنهاد قبلاً بررسی شده است.")
    if row.payload_hash != payload.payload_hash:
        raise HTTPException(
            409, "محتوای پیشنهاد تغییر کرده است؛ پیش‌نمایش را دوباره بررسی کنید."
        )
    stored_hash = hashlib.sha256(
        json.dumps(
            row.payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()
    if stored_hash != row.payload_hash:
        raise HTTPException(409, "هش محتوای ذخیره‌شده معتبر نیست.")
    row.reviewed_by = user.id
    row.reviewed_at = datetime.now(UTC)
    if payload.decision == "reject":
        row.status = "rejected"
        db.add(AuditEvent(
            company_id=company_id, actor_id=user.id,
            action="ai_proposal_rejected", entity="ai_operation_proposal",
            entity_id=str(row.id), details={"payload_hash": row.payload_hash},
        ))
        db.commit()
        db.refresh(row)
        return {**_proposal_out(row), "execution": "not_executed",
                "message": "پیشنهاد رد شد و هیچ سندی ایجاد نشد."}

    # Lock company row to serialize journal numbering and revalidate at execution time.
    db.scalar(select(Company).where(Company.id == company_id).with_for_update())
    try:
        proposal = ProposalPayload.model_validate(row.payload)
        service.validate_proposal_accounts(db, company_id, proposal)
        postings = [
            Posting(
                account=line.account_id, debit=line.debit, credit=line.credit,
                name=line.description or "", contact=line.contact_id,
                project=line.project_id, cost_center=line.cost_center_id,
                contract=line.contract_id,
            )
            for line in proposal.lines
        ]
        entry = finance.create_journal(
            db, company_id, user.id, proposal.entry_date, proposal.description,
            postings, source="ai_agent", source_id=row.id, operation_id=row.id,
            post=False,
        )
    except (finance.FinanceError, ValueError) as exc:
        db.rollback()
        raise HTTPException(422, str(exc)) from exc
    row.status = "executed"
    row.executed_by = user.id
    row.executed_at = datetime.now(UTC)
    row.execution_result = {
        "journal_entry_id": str(entry.id),
        "entry_number": entry.entry_number,
        "status": entry.status,
        "source": "ai_agent",
    }
    db.add(AuditEvent(
        company_id=company_id, actor_id=user.id,
        action="ai_proposal_executed", entity="ai_operation_proposal",
        entity_id=str(row.id),
        details={"journal_entry_id": str(entry.id), "payload_hash": row.payload_hash,
                 "journal_status": entry.status},
    ))
    db.commit()
    db.refresh(row)
    return {
        **_proposal_out(row),
        "execution": "draft_created",
        "message": "سند پیش‌نویس ایجاد شد؛ ثبت قطعی آن نیازمند گردش تأیید مستقل حسابداری است.",
    }
