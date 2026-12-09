"""Company-scoped RAG retrieval and deterministic financial intelligence."""
import hashlib
import re
import statistics
from collections import defaultdict
from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select, func, and_, or_
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.api.routes.financial import access
from app.models.accounting import Account, JournalEntry, JournalLine
from app.models.financial_intelligence import RAGDocument, RAGChunk
from app.models.finance import BankMovement
from app.models.identity import User

router = APIRouter(prefix="/api/v1/companies/{company_id}/intelligence", tags=["Financial Intelligence"])
Db = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


class DocumentIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    title: str = Field(min_length=1, max_length=240)
    content: str = Field(min_length=30, max_length=1_000_000)
    source_type: str = Field(default="company_document", pattern="^(company_document|policy|contract|invoice_note|meeting_note|other)$")
    source_ref: str | None = Field(default=None, max_length=160)
    metadata: dict = Field(default_factory=dict)


def _chunks(text: str, size: int = 1400, overlap: int = 180):
    clean = re.sub(r"\\s+", " ", text).strip()
    out, start = [], 0
    while start < len(clean):
        end = min(len(clean), start + size)
        if end < len(clean):
            boundary = clean.rfind(" ", start, end)
            if boundary > start + size // 2:
                end = boundary
        piece = clean[start:end].strip()
        if piece:
            out.append(piece)
        if end >= len(clean):
            break
        start = max(start + 1, end - overlap)
    return out


@router.post("/documents", status_code=201)
def ingest_document(company_id: UUID, payload: DocumentIn, db: Db, user: CurrentUser):
    role = access(db, company_id, user)
    if role not in {"owner", "admin", "accountant"}:
        raise HTTPException(403, "مجوز افزودن سند دانشی را ندارید.")
    digest = hashlib.sha256(payload.content.encode("utf-8")).hexdigest()
    existing = db.scalar(select(RAGDocument).where(
        RAGDocument.company_id == company_id, RAGDocument.content_hash == digest
    ))
    if existing:
        return {"id": str(existing.id), "duplicate": True, "chunks": db.scalar(
            select(func.count(RAGChunk.id)).where(RAGChunk.company_id == company_id, RAGChunk.document_id == existing.id)
        ) or 0}
    doc = RAGDocument(company_id=company_id, title=payload.title, source_type=payload.source_type,
        source_ref=payload.source_ref, content_hash=digest, metadata_json=payload.metadata, created_by=user.id)
    db.add(doc)
    db.flush()
    pieces = _chunks(payload.content)
    db.add_all([RAGChunk(company_id=company_id, document_id=doc.id, chunk_index=i,
        content=piece, token_estimate=max(1, len(piece)//4)) for i, piece in enumerate(pieces)])
    db.commit()
    return {"id": str(doc.id), "duplicate": False, "chunks": len(pieces), "content_hash": digest}


@router.get("/documents")
def list_documents(company_id: UUID, db: Db, user: CurrentUser):
    access(db, company_id, user)
    docs = db.scalars(select(RAGDocument).where(RAGDocument.company_id == company_id)
        .order_by(RAGDocument.created_at.desc()).limit(200)).all()
    return [{"id": str(d.id), "title": d.title, "source_type": d.source_type,
        "source_ref": d.source_ref, "created_at": d.created_at} for d in docs]


@router.post("/search")
def retrieve(company_id: UUID, query: str = Query(min_length=2, max_length=500),
             limit: int = Query(default=8, ge=1, le=20), db: Db = None, user: User = None):
    access(db, company_id, user)
    terms = [t for t in re.findall(r"[\\wآ-ی]{2,}", query.casefold())][:12]
    if not terms:
        return {"query": query, "results": [], "basis": "company_documents"}
    filters = [RAGChunk.company_id == company_id]
    match = [RAGChunk.content.ilike(f"%{term}%") for term in terms]
    rows = db.scalars(select(RAGChunk).where(*filters, *match)
        .order_by(RAGChunk.created_at.desc()).limit(200)).all()
    scored = []
    for chunk in rows:
        text = chunk.content.casefold()
        score = sum(text.count(term) for term in terms)
        doc = db.scalar(select(RAGDocument).where(
            RAGDocument.company_id == company_id, RAGDocument.id == chunk.document_id))
        if doc:
            scored.append((score, chunk, doc))
    scored.sort(key=lambda x: (-x[0], x[2].created_at))
    results = [{"citation_id": f"doc:{doc.id}:chunk:{chunk.chunk_index}",
        "document_id": str(doc.id), "title": doc.title, "source_type": doc.source_type,
        "source_ref": doc.source_ref, "chunk_index": chunk.chunk_index,
        "relevance_score": score, "excerpt": chunk.content[:1800]} for score, chunk, doc in scored[:limit]]
    return {"query": query, "results": results, "basis": "company_documents_lexical", "note": "نتایج فقط از اسناد همین شرکت بازیابی شده‌اند؛ امتیاز، رتبه‌بندی واژگانی است نه احتمال صحت."}


@router.get("/trends")
def financial_trends(company_id: UUID, months: int = Query(default=12, ge=3, le=36),
                     db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    access(db, company_id, user)
    # Pull requested calendar window; aggregate only posted ledger movements.
    from datetime import date as Date, timedelta
    today = Date.today()
    first_month = (today.year * 12 + today.month - 1) - (months - 1)
    keys=[]
    for i in range(months):
        y,m=divmod(first_month+i,12); keys.append(f"{y:04d}-{m+1:02d}")
    agg=defaultdict(lambda: {"revenue":0,"expense":0})
    # Query all months in the requested window.
    rows = db.execute(select(
        func.to_char(func.date_trunc("month", JournalEntry.entry_date), "YYYY-MM").label("month"),
        Account.account_type,
        func.coalesce(func.sum(JournalLine.debit),0).label("debit"),
        func.coalesce(func.sum(JournalLine.credit),0).label("credit")
    ).join(JournalLine, and_(JournalLine.company_id==JournalEntry.company_id, JournalLine.journal_entry_id==JournalEntry.id))
      .join(Account, and_(Account.company_id==JournalLine.company_id, Account.id==JournalLine.account_id))
      .where(JournalEntry.company_id==company_id, JournalEntry.status=="posted",
        JournalEntry.entry_date>=Date(int(keys[0][:4]),int(keys[0][5:]),1))
      .group_by("month",Account.account_type)).all()
    for r in rows:
        if r.account_type=="revenue": agg[r.month]["revenue"] += int(r.credit)-int(r.debit)
        if r.account_type=="expense": agg[r.month]["expense"] += int(r.debit)-int(r.credit)
    series=[{"month":k, **agg[k], "net_profit":agg[k]["revenue"]-agg[k]["expense"]} for k in keys]
    return {"company_id":str(company_id),"basis":"posted_only","currency_unit":"base_currency_unit",
        "months":months,"series":series,"method":"monthly aggregation from posted journal lines"}


@router.get("/anomalies")
def financial_anomalies(company_id: UUID, months: int = Query(default=12, ge=3, le=36),
                         db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    access(db, company_id, user)
    from datetime import date as Date
    today=Date.today(); first=(today.year*12+today.month-1)-(months-1)
    y,m=divmod(first,12); start=Date(y,m+1,1)
    rows=db.execute(select(
        func.to_char(func.date_trunc("month",JournalEntry.entry_date),"YYYY-MM").label("month"),
        Account.id,Account.code,Account.name,
        func.coalesce(func.sum(JournalLine.debit-JournalLine.credit),0).label("net")
    ).join(JournalLine,and_(JournalLine.company_id==JournalEntry.company_id,JournalLine.journal_entry_id==JournalEntry.id))
      .join(Account,and_(Account.company_id==JournalLine.company_id,Account.id==JournalLine.account_id))
      .where(JournalEntry.company_id==company_id,JournalEntry.status=="posted",
        JournalEntry.entry_date>=start,Account.account_type=="expense")
      .group_by("month",Account.id,Account.code,Account.name)).all()
    by_account=defaultdict(dict)
    for r in rows: by_account[(str(r.id),r.code,r.name)][r.month]=int(r.net)
    anomalies=[]
    for (aid,code,name), values in by_account.items():
        series=[values.get(k,0) for k in sorted(values)]
        nonzero=[v for v in series if v>0]
        if len(nonzero)>=4:
            med=statistics.median(nonzero)
            deviations=[abs(v-med) for v in nonzero]
            mad=statistics.median(deviations)
            for month,value in values.items():
                if value>0 and value>med*2.5 and (mad==0 or value-med>3*mad):
                    anomalies.append({"type":"expense_spike","severity":"review","month":month,
                        "account_id":aid,"account_code":code,"account":name,"amount":value,
                        "historical_median":int(med),"rule":"بیش از ۲٫۵ برابر میانه و بیش از ۳ برابر MAD"})
    unmatched=db.scalar(select(func.count(BankMovement.id)).where(
        BankMovement.company_id==company_id,BankMovement.line_id.is_(None))) or 0
    if unmatched:
        anomalies.append({"type":"unmatched_bank_movements","severity":"review",
            "count":int(unmatched),"rule":"گردش بانکی بدون اتصال به ردیف دفتر؛ به‌تنهایی اثبات خطا نیست."})
    return {"company_id":str(company_id),"basis":"posted_only_plus_unmatched_bank_feed",
        "anomalies":anomalies,"count":len(anomalies),
        "limitations":["این‌ها هشدارهای قاعده‌محورند، نه اثبات تقلب یا اشتباه.","برای تشخیص آماری هزینه، حداقل چهار ماه دارای مبلغ مثبت لازم است."]}
