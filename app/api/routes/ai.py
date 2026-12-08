from __future__ import annotations
import hashlib, json
from datetime import datetime, timezone
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.api.deps import get_current_user, get_db
from app.ai.providers import get_provider, ProviderError, generate_financial_answer
from app.core.config import settings
from app.models.identity import User, Company, CompanyMember, Role, AuthSession
from app.models.ai_workspace import AIConversation, AIMessage, AIOperationProposal
from app.models.accounting import JournalEntry, JournalLine, Account, Contact
from app.services import finance
from app.api.routes.financial import access

router = APIRouter(prefix="/api/v1", tags=["AI Workspace"])

class ConversationIn(BaseModel):
    title: str = Field(default="گفت‌وگوی جدید", min_length=1, max_length=180)

class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=8000)

class ProposalIn(BaseModel):
    operation_type: str = Field(pattern="^journal_draft$")
    title: str = Field(min_length=1, max_length=180)
    payload: dict

class ReviewIn(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    payload_hash: str = Field(min_length=64, max_length=64)

class ToolIn(BaseModel):
    tool: str = Field(pattern="^(financial_summary|trial_balance|recent_entries|party_lookup)$")
    arguments: dict = Field(default_factory=dict)


def _company_role(db: Session, company_id: UUID, user: User):
    role = access(db, company_id, user)
    return role

def _context(db: Session, company_id: UUID) -> tuple[str, dict]:
    company = db.get(Company, company_id)
    balances = finance.report_balances(db, company_id, None, None)
    rows = [{"code": r.code, "account": r.name, "type": r.account_type,
             "debit": int(r.debit or 0), "credit": int(r.credit or 0)} for r in balances]
    revenue = sum(x["credit"]-x["debit"] for x in rows if x["type"] == "revenue")
    expense = sum(x["debit"]-x["credit"] for x in rows if x["type"] == "expense")
    posted = db.scalar(select(func.count(JournalEntry.id)).where(JournalEntry.company_id==company_id, JournalEntry.status=="posted")) or 0
    contacts = db.scalar(select(func.count(Contact.id)).where(Contact.company_id==company_id, Contact.is_active.is_(True))) or 0
    summary = {"company": company.name if company else "شرکت", "currency": company.currency_code if company else "IRR",
               "posted_entries": int(posted), "active_contacts": int(contacts), "revenue": revenue,
               "expense": expense, "net_profit": revenue-expense, "account_balances": rows[:80],
               "source": "posted_journal_entries_only"}
    context = json.dumps(summary, ensure_ascii=False, default=str)
    return context, summary

@router.get("/ai/health")
def ai_health():
    try: result = get_provider().health()
    except ProviderError as exc: result = {"available": False, "error": str(exc)}
    return {**result, "enabled": settings.ai_enabled,
            "deployment": "local" if settings.ai_provider == "ollama" else "configured-provider",
            "mode": "safe", "tools": ["financial_summary", "trial_balance", "recent_entries", "party_lookup"]}

@router.get("/companies/{company_id}/ai/workspace")
def workspace(company_id: UUID, db: Session=Depends(get_db), user: User=Depends(get_current_user)):
    role = _company_role(db, company_id, user)
    _, summary = _context(db, company_id)
    return {"company_id": str(company_id), "role": role, "context": summary,
            "ai": ai_health(), "capabilities": {"chat": True, "history": True,
            "proposal_preview": True, "approval": role in {"owner", "admin"},
            "financial_write_execution": False}}

@router.get("/companies/{company_id}/ai/conversations")
def list_conversations(company_id: UUID, db: Session=Depends(get_db), user: User=Depends(get_current_user)):
    _company_role(db, company_id, user)
    rows = db.scalars(select(AIConversation).where(AIConversation.company_id==company_id).order_by(AIConversation.updated_at.desc()).limit(100)).all()
    return [{"id":str(x.id),"title":x.title,"created_at":x.created_at,"updated_at":x.updated_at} for x in rows]

@router.post("/companies/{company_id}/ai/conversations", status_code=201)
def create_conversation(company_id: UUID, payload: ConversationIn, db: Session=Depends(get_db), user: User=Depends(get_current_user)):
    _company_role(db, company_id, user)
    row=AIConversation(company_id=company_id,created_by=user.id,title=payload.title.strip())
    db.add(row); db.commit(); db.refresh(row)
    return {"id":str(row.id),"title":row.title}

@router.get("/companies/{company_id}/ai/conversations/{conversation_id}")
def conversation_detail(company_id: UUID, conversation_id: UUID, db: Session=Depends(get_db), user: User=Depends(get_current_user)):
    _company_role(db, company_id, user)
    row=db.scalar(select(AIConversation).where(AIConversation.company_id==company_id,AIConversation.id==conversation_id))
    if not row: raise HTTPException(404,"گفت‌وگو پیدا نشد.")
    messages=db.scalars(select(AIMessage).where(AIMessage.company_id==company_id,AIMessage.conversation_id==conversation_id).order_by(AIMessage.created_at)).all()
    proposals=db.scalars(select(AIOperationProposal).where(AIOperationProposal.company_id==company_id,AIOperationProposal.conversation_id==conversation_id).order_by(AIOperationProposal.created_at.desc())).all()
    return {"id":str(row.id),"title":row.title,"messages":[{"id":str(m.id),"role":m.role,"content":m.content,"metadata":m.metadata_json,"created_at":m.created_at} for m in messages],"proposals":[_proposal_out(p) for p in proposals]}

def _proposal_out(p):
    return {"id":str(p.id),"operation_type":p.operation_type,"title":p.title,"payload":p.payload,"payload_hash":p.payload_hash,"status":p.status,"created_at":p.created_at}

@router.post("/companies/{company_id}/ai/conversations/{conversation_id}/messages", status_code=201)
def send_message(company_id: UUID, conversation_id: UUID, payload: ChatIn, db: Session=Depends(get_db), user: User=Depends(get_current_user)):
    _company_role(db, company_id, user)
    conv=db.scalar(select(AIConversation).where(AIConversation.company_id==company_id,AIConversation.id==conversation_id))
    if not conv: raise HTTPException(404,"گفت‌وگو پیدا نشد.")
    text=payload.message.strip()
    user_msg=AIMessage(company_id=company_id,conversation_id=conversation_id,role="user",content=text)
    db.add(user_msg); db.flush()
    context, facts = _context(db, company_id)
    answer, mode = generate_financial_answer(text, context)
    assistant=AIMessage(company_id=company_id,conversation_id=conversation_id,role="assistant",content=answer,metadata_json={"mode":mode,"source":"posted_journal_entries_only"})
    db.add(assistant)
    if conv.title == "گفت‌وگوی جدید": conv.title=text[:70]
    conv.updated_at=datetime.now(timezone.utc)
    db.commit(); db.refresh(assistant)
    return {"user_message":{"id":str(user_msg.id),"role":"user","content":text},"assistant_message":{"id":str(assistant.id),"role":"assistant","content":answer,"metadata":assistant.metadata_json},"mode":mode,"context_summary":{k:facts[k] for k in ("posted_entries","revenue","expense","net_profit","source")}}

@router.post("/companies/{company_id}/ai/tools")
def run_tool(company_id: UUID, payload: ToolIn, db: Session=Depends(get_db), user: User=Depends(get_current_user)):
    _company_role(db, company_id, user)
    if payload.tool == "financial_summary":
        _, facts = _context(db, company_id); return {"tool":payload.tool,"result":facts}
    if payload.tool == "trial_balance":
        rows=finance.report_balances(db,company_id,None,None)
        return {"tool":payload.tool,"result":[{"account_id":str(r.id),"code":r.code,"name":r.name,"debit":int(r.debit or 0),"credit":int(r.credit or 0)} for r in rows]}
    if payload.tool == "recent_entries":
        rows=db.scalars(select(JournalEntry).where(JournalEntry.company_id==company_id,JournalEntry.status=="posted").order_by(JournalEntry.entry_date.desc()).limit(20)).all()
        return {"tool":payload.tool,"result":[{"id":str(r.id),"number":r.entry_number,"date":r.entry_date,"description":r.description} for r in rows]}
    name=str(payload.arguments.get("name", "")).strip()
    if not name: raise HTTPException(422,"نام طرف حساب را در arguments.name وارد کنید.")
    rows=db.scalars(select(Contact).where(Contact.company_id==company_id,Contact.is_active.is_(True),Contact.name.ilike(f"%{name[:80]}%")).limit(20)).all()
    return {"tool":payload.tool,"result":[{"id":str(r.id),"name":r.name,"type":r.contact_type} for r in rows]}

@router.post("/companies/{company_id}/ai/conversations/{conversation_id}/proposals", status_code=201)
def create_proposal(company_id: UUID, conversation_id: UUID, payload: ProposalIn, db: Session=Depends(get_db), user: User=Depends(get_current_user)):
    _company_role(db, company_id, user)
    conv=db.scalar(select(AIConversation).where(AIConversation.company_id==company_id,AIConversation.id==conversation_id))
    if not conv: raise HTTPException(404,"گفت‌وگو پیدا نشد.")
    # Strict preview-only allowlist; validate payload shape before persisting.
    if payload.operation_type == "journal_draft":
        if set(payload.payload)-{"entry_date","description","lines"} or not isinstance(payload.payload.get("lines"),list) or not payload.payload["lines"]:
            raise HTTPException(422,"ساختار پیش‌نویس سند معتبر نیست.")
        total_debit=total_credit=0
        for line in payload.payload["lines"]:
            if set(line)-{"account_id","debit","credit","description"}: raise HTTPException(422,"فیلد غیرمجاز در ردیف سند.")
            aid=line.get("account_id")
            if not aid or not db.scalar(select(Account.id).where(Account.company_id==company_id,Account.id==aid,Account.is_active.is_(True),Account.is_group.is_(False))): raise HTTPException(422,"حساب انتخاب‌شده معتبر نیست.")
            debit=int(line.get("debit",0)); credit=int(line.get("credit",0))
            if debit<0 or credit<0 or (debit>0 and credit>0) or (debit==0 and credit==0): raise HTTPException(422,"مبلغ بدهکار/بستانکار نامعتبر است.")
            total_debit+=debit; total_credit+=credit
        if total_debit != total_credit: raise HTTPException(422,"پیش‌نمایش سند تراز نیست.")
    clean=json.loads(json.dumps(payload.payload,ensure_ascii=False,sort_keys=True,default=str))
    digest=hashlib.sha256(json.dumps(clean,ensure_ascii=False,sort_keys=True,separators=(",",":" )).encode()).hexdigest()
    row=AIOperationProposal(company_id=company_id,conversation_id=conversation_id,created_by=user.id,operation_type=payload.operation_type,title=payload.title,payload=clean,payload_hash=digest,status="pending")
    db.add(row); db.commit(); db.refresh(row)
    return _proposal_out(row)

@router.post("/companies/{company_id}/ai/proposals/{proposal_id}/review")
def review_proposal(company_id: UUID, proposal_id: UUID, payload: ReviewIn, db: Session=Depends(get_db), user: User=Depends(get_current_user)):
    role=_company_role(db,company_id,user)
    if role not in {"owner","admin"}: raise HTTPException(403,"فقط مالک یا مدیر شرکت می‌تواند پیشنهاد عملیات را تأیید کند.")
    row=db.scalar(select(AIOperationProposal).where(AIOperationProposal.company_id==company_id,AIOperationProposal.id==proposal_id).with_for_update())
    if not row: raise HTTPException(404,"پیشنهاد پیدا نشد.")
    if row.status != "pending": raise HTTPException(409,"این پیشنهاد قبلاً بررسی شده است.")
    if row.payload_hash != payload.payload_hash: raise HTTPException(409,"محتوای پیشنهاد تغییر کرده است؛ پیش‌نمایش را دوباره بررسی کنید.")
    # Approval is recorded against the immutable payload hash. Financial execution is deliberately not triggered here.
    row.status="approved" if payload.decision=="approve" else "rejected"
    row.reviewed_by=user.id; row.reviewed_at=datetime.now(timezone.utc)
    db.commit(); db.refresh(row)
    return {**_proposal_out(row),"execution":"not_executed","message":"تصمیم ثبت شد؛ اجرای عملیات مالی در فاز اتصال امن Agent به سرویس‌های مالی انجام می‌شود."}
