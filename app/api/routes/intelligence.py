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
from app.models.accounting import Account, JournalEntry, JournalLine, Contact
from app.models.financial_intelligence import RAGDocument, RAGChunk
from app.models.finance import BankMovement, Invoice, Payment
from app.models.banking import BankAccount, BankTransaction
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


def _open_invoices(db, company_id):
    """Return posted invoices net of posted payments, scoped to one tenant."""
    paid = (select(Payment.company_id.label("company_id"),
                   Payment.invoice_id.label("invoice_id"),
                   func.coalesce(func.sum(Payment.amount), 0).label("paid"))
            .join(JournalEntry, and_(JournalEntry.company_id == Payment.company_id,
                                     JournalEntry.id == Payment.journal_id))
            .where(Payment.company_id == company_id, JournalEntry.status == "posted")
            .group_by(Payment.company_id, Payment.invoice_id).subquery())
    rows = db.execute(select(
        Invoice.id, Invoice.direction, Invoice.number, Invoice.contact_id,
        Contact.name.label("contact_name"), Invoice.issued_on, Invoice.due_date,
        Invoice.amount, Invoice.tax, Invoice.discount,
        func.coalesce(paid.c.paid, 0).label("paid")
    ).join(Contact, and_(Contact.company_id == Invoice.company_id,
                         Contact.id == Invoice.contact_id))
      .join(JournalEntry, and_(JournalEntry.company_id == Invoice.company_id,
                              JournalEntry.id == Invoice.journal_id))
      .outerjoin(paid, and_(paid.c.company_id == Invoice.company_id,
                            paid.c.invoice_id == Invoice.id))
      .where(Invoice.company_id == company_id, JournalEntry.status == "posted")
      .order_by(Invoice.due_date.asc())).all()
    result = []
    for r in rows:
        gross = int(r.amount) + int(r.tax) - int(r.discount)
        balance = max(0, gross - int(r.paid))
        if balance:
            result.append({
                "invoice_id": str(r.id), "direction": r.direction,
                "number": r.number, "contact_id": str(r.contact_id),
                "contact": r.contact_name, "issued_on": r.issued_on.isoformat(),
                "due_date": r.due_date.isoformat(), "gross": gross,
                "paid": int(r.paid), "outstanding": balance,
            })
    return result


def _cash_position(db, company_id):
    rows = db.execute(select(
        Account.id, Account.code, Account.name, Account.normal_balance,
        func.coalesce(func.sum(JournalLine.debit), 0).label("debit"),
        func.coalesce(func.sum(JournalLine.credit), 0).label("credit")
    ).join(JournalLine, and_(JournalLine.company_id == Account.company_id,
                             JournalLine.account_id == Account.id))
      .join(JournalEntry, and_(JournalEntry.company_id == JournalLine.company_id,
                               JournalEntry.id == JournalLine.journal_entry_id))
      .where(Account.company_id == company_id, Account.is_cash_equivalent.is_(True),
             JournalEntry.status == "posted")
      .group_by(Account.id, Account.code, Account.name, Account.normal_balance)).all()
    total = 0
    accounts = []
    for r in rows:
        balance = int(r.debit) - int(r.credit) if r.normal_balance == "debit" else int(r.credit) - int(r.debit)
        total += balance
        accounts.append({"account_id": str(r.id), "code": r.code,
                         "account": r.name, "balance": balance})
    return total, accounts


@router.get("/cash-forecast")
def cash_forecast(company_id: UUID, months: int = Query(default=6, ge=1, le=12),
                  collection_rate: float = Query(default=0.85, ge=0, le=1),
                  payment_rate: float = Query(default=0.95, ge=0, le=1),
                  db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    access(db, company_id, user)
    from datetime import date as Date
    today = Date.today()
    opening, cash_accounts = _cash_position(db, company_id)
    invoices = _open_invoices(db, company_id)
    buckets = []
    for offset in range(months):
        month_index = today.year * 12 + today.month - 1 + offset
        year, month0 = divmod(month_index, 12)
        month_start = Date(year, month0 + 1, 1)
        next_index = month_index + 1
        ny, nm0 = divmod(next_index, 12)
        month_end = Date(ny, nm0 + 1, 1)
        inflows = sum(round(x["outstanding"] * collection_rate) for x in invoices
                      if x["direction"] == "sale"
                      and Date.fromisoformat(x["due_date"]) < month_end
                      and (Date.fromisoformat(x["due_date"]) >= month_start or offset == 0))
        outflows = sum(round(x["outstanding"] * payment_rate) for x in invoices
                       if x["direction"] == "purchase"
                       and Date.fromisoformat(x["due_date"]) < month_end
                       and (Date.fromisoformat(x["due_date"]) >= month_start or offset == 0))
        net = inflows - outflows
        buckets.append({"month": month_start.strftime("%Y-%m"), "opening_cash": opening if offset == 0 else None,
                        "expected_collections": inflows, "expected_payments": outflows,
                        "net_scheduled_flow": net})
    running = opening
    for item in buckets:
        item["opening_cash"] = running
        running += item["net_scheduled_flow"]
        item["projected_closing_cash"] = running
        item["risk"] = "critical" if running < 0 else ("warning" if running < opening * 0.25 else "normal")
    return {"company_id": str(company_id), "basis": "posted_cash_balances_plus_open_posted_invoices",
            "currency_unit": "base_currency_unit", "opening_cash": opening,
            "cash_accounts": cash_accounts, "months": buckets,
            "assumptions": {"collection_rate": collection_rate, "payment_rate": payment_rate,
                "invoice_basis": "posted invoices less posted payments",
                "scope": "known invoice due dates only; payroll, taxes, recurring costs and unbilled sales are not forecast"},
            "limitations": ["این خروجی سناریوی جریان نقدی مبتنی بر فاکتورهای ثبت‌شده است، نه پیش‌بینی کامل بودجه نقدی.",
                "درصد وصول و پرداخت فرض کاربر است و باید با سابقه شرکت تنظیم شود."]}


@router.get("/receivables-payables")
def receivables_payables(company_id: UUID, db: Session = Depends(get_db),
                         user: User = Depends(get_current_user)):
    access(db, company_id, user)
    from datetime import date as Date
    today = Date.today()
    invoices = _open_invoices(db, company_id)
    summaries = {}
    details = []
    for item in invoices:
        days = (today - Date.fromisoformat(item["due_date"])).days
        overdue = max(0, days)
        item["days_overdue"] = overdue
        item["aging_bucket"] = ("overdue_90_plus" if overdue > 90 else
            "overdue_31_90" if overdue > 30 else "overdue_1_30" if overdue > 0 else "not_due")
        key = (item["direction"], item["contact_id"], item["contact"])
        row = summaries.setdefault(key, {"direction": item["direction"], "contact_id": item["contact_id"],
            "contact": item["contact"], "invoice_count": 0, "outstanding": 0, "overdue": 0})
        row["invoice_count"] += 1
        row["outstanding"] += item["outstanding"]
        if overdue: row["overdue"] += item["outstanding"]
        details.append(item)
    by_party = sorted(summaries.values(), key=lambda x: x["outstanding"], reverse=True)
    total_ar = sum(x["outstanding"] for x in by_party if x["direction"] == "sale")
    total_ap = sum(x["outstanding"] for x in by_party if x["direction"] == "purchase")
    aging = {k: {"receivables": 0, "payables": 0} for k in
             ["not_due", "overdue_1_30", "overdue_31_90", "overdue_90_plus"]}
    for item in details:
        side = "receivables" if item["direction"] == "sale" else "payables"
        aging[item["aging_bucket"]][side] += item["outstanding"]
    return {"company_id": str(company_id), "basis": "posted_invoices_less_posted_payments",
        "totals": {"receivables": total_ar, "payables": total_ap, "net_position": total_ar-total_ap},
        "aging": aging, "by_contact": by_party, "invoices": details[:500],
        "currency_unit": "base_currency_unit"}


@router.get("/performance")
def financial_performance(company_id: UUID, months: int = Query(default=12, ge=3, le=36),
                           db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    access(db, company_id, user)
    from datetime import date as Date
    today = Date.today()
    first_month = today.year * 12 + today.month - 1 - (months - 1)
    keys = []
    for i in range(months):
        y, m0 = divmod(first_month + i, 12)
        keys.append(f"{y:04d}-{m0+1:02d}")
    agg = defaultdict(lambda: {"revenue": 0, "expense": 0})
    rows = db.execute(select(
        func.to_char(func.date_trunc("month", JournalEntry.entry_date), "YYYY-MM").label("month"),
        Account.account_type,
        func.coalesce(func.sum(JournalLine.debit), 0).label("debit"),
        func.coalesce(func.sum(JournalLine.credit), 0).label("credit")
    ).join(JournalLine, and_(JournalLine.company_id == JournalEntry.company_id,
                             JournalLine.journal_entry_id == JournalEntry.id))
      .join(Account, and_(Account.company_id == JournalLine.company_id,
                          Account.id == JournalLine.account_id))
      .where(JournalEntry.company_id == company_id, JournalEntry.status == "posted",
             JournalEntry.entry_date >= Date(int(keys[0][:4]), int(keys[0][5:]), 1))
      .group_by("month", Account.account_type)).all()
    for r in rows:
        if r.account_type == "revenue": agg[r.month]["revenue"] += int(r.credit)-int(r.debit)
        elif r.account_type == "expense": agg[r.month]["expense"] += int(r.debit)-int(r.credit)
    series = []
    for key in keys:
        revenue, expense = agg[key]["revenue"], agg[key]["expense"]
        profit = revenue - expense
        series.append({"month": key, "revenue": revenue, "expense": expense,
            "gross_operating_result": profit,
            "profit_margin_percent": round(profit/revenue*100, 2) if revenue > 0 else None})
    total_revenue = sum(x["revenue"] for x in series)
    total_expense = sum(x["expense"] for x in series)
    total_profit = total_revenue - total_expense
    active = [x for x in series if x["revenue"] or x["expense"]]
    first_active = active[0] if active else None
    last_active = active[-1] if active else None
    change = None
    if first_active and last_active and first_active is not last_active and first_active["revenue"]:
        change = round((last_active["revenue"]-first_active["revenue"])/first_active["revenue"]*100, 2)
    return {"company_id": str(company_id), "basis": "posted_journal_entries_only",
        "currency_unit": "base_currency_unit", "months": months,
        "totals": {"revenue": total_revenue, "expense": total_expense,
                   "operating_result": total_profit,
                   "profit_margin_percent": round(total_profit/total_revenue*100, 2) if total_revenue else None,
                   "revenue_change_first_to_last_percent": change},
        "series": series,
        "method": "account_type aggregation of posted journal lines; not a statutory gross-margin calculation"}


@router.get("/alerts")
def financial_alerts(company_id: UUID, db: Session = Depends(get_db),
                     user: User = Depends(get_current_user)):
    access(db, company_id, user)
    from datetime import date as Date, timedelta
    today = Date.today()
    invoices = _open_invoices(db, company_id)
    alerts = []
    ar = [x for x in invoices if x["direction"] == "sale"]
    ap = [x for x in invoices if x["direction"] == "purchase"]
    overdue_ar = [x for x in ar if Date.fromisoformat(x["due_date"]) < today]
    overdue_ap = [x for x in ap if Date.fromisoformat(x["due_date"]) < today]
    for side, rows in [("receivable", overdue_ar), ("payable", overdue_ap)]:
        for item in rows:
            days = (today-Date.fromisoformat(item["due_date"])).days
            alerts.append({"type": f"overdue_{side}", "severity": "high" if days > 30 else "medium",
                "title": f"فاکتور {'دریافتنی' if side == 'receivable' else 'پرداختنی'} سررسیدگذشته",
                "description": f"{item['contact']} — فاکتور {item['number']}، {days} روز تأخیر",
                "amount": item["outstanding"], "reference": item["invoice_id"]})
    ar_total = sum(x["outstanding"] for x in ar)
    party_totals = defaultdict(int)
    for item in ar: party_totals[item["contact"]] += item["outstanding"]
    if ar_total and party_totals:
        name, amount = max(party_totals.items(), key=lambda x:x[1])
        share = amount/ar_total*100
        if share >= 40:
            alerts.append({"type":"receivable_concentration","severity":"medium",
                "title":"تمرکز بالای مطالبات روی یک مشتری",
                "description":f"{name} حدود {share:.1f}% از مطالبات باز را تشکیل می‌دهد.",
                "amount":amount,"reference":None})
    cash, _ = _cash_position(db, company_id)
    next_30_ar = sum(x["outstanding"] for x in ar if Date.fromisoformat(x["due_date"]) <= today+timedelta(days=30))
    next_30_ap = sum(x["outstanding"] for x in ap if Date.fromisoformat(x["due_date"]) <= today+timedelta(days=30))
    if cash + next_30_ar*0.85 - next_30_ap*0.95 < 0:
        alerts.append({"type":"near_term_cash_risk","severity":"high",
            "title":"ریسک کسری نقدینگی در ۳۰ روز آینده",
            "description":"با فرض وصول ۸۵٪ مطالبات و پرداخت ۹۵٪ بدهی‌های سررسیدشونده، مانده نقدی ممکن است منفی شود.",
            "amount":cash+round(next_30_ar*0.85)-round(next_30_ap*0.95),"reference":None})
    # Compare latest two complete month buckets from posted ledger.
    performance = financial_performance(company_id, 6, db, user)
    series = performance["series"]
    nonempty = [x for x in series if x["revenue"] or x["expense"]]
    if len(nonempty) >= 2:
        prev, latest = nonempty[-2], nonempty[-1]
        if prev["revenue"] > 0 and latest["revenue"] < prev["revenue"]*0.8:
            alerts.append({"type":"revenue_decline","severity":"medium",
                "title":"کاهش محسوس درآمد ثبت‌شده",
                "description":f"درآمد ماه {latest['month']} نسبت به {prev['month']} بیش از ۲۰٪ کاهش داشته است.",
                "amount":latest["revenue"],"reference":None})
    return {"company_id":str(company_id),"generated_on":today.isoformat(),
        "count":len(alerts),"alerts":alerts,
        "basis":"deterministic_rules_on_posted_ledger_and_open_invoices",
        "limitations":["هشدارها ابزار غربالگری‌اند و جایگزین بررسی حسابدار نیستند.",
            "فاکتورهای ثبت‌نشده یا گردش‌های خارج از سیستم در محاسبات دیده نمی‌شوند."]}



# ---------------------------------------------------------------------------
# Phase 10.3 — Bank-aware liquidity intelligence
# Combines imported statement balances/transactions with posted ledger cash.
# Bank statement data is not treated as posted accounting data.
# ---------------------------------------------------------------------------
@router.get("/liquidity-report")
def comprehensive_liquidity_report(
    company_id: UUID,
    months: int = Query(default=6, ge=1, le=12),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    access(db, company_id, user)
    from datetime import date as Date
    from app.models.banking import BankAccount, BankTransaction

    today = Date.today()
    _, ledger_cash_accounts = _cash_position(db, company_id)
    ledger_by_id = {x["account_id"]: x for x in ledger_cash_accounts}

    bank_accounts = db.scalars(
        select(BankAccount).where(
            BankAccount.company_id == company_id,
            BankAccount.is_active.is_(True)
        ).order_by(BankAccount.bank_name, BankAccount.display_name)
    ).all()

    account_rows = []
    total_statement_cash = 0
    total_ledger_cash = 0
    accounts_with_statement_balance = 0
    unmatched_count = 0
    tx_rows = db.scalars(
        select(BankTransaction).where(
            BankTransaction.company_id == company_id,
            BankTransaction.booked_on >= Date(today.year - 1, today.month, 1)
        ).order_by(BankTransaction.booked_on.desc())
    ).all()

    tx_by_account = defaultdict(list)
    for tx in tx_rows:
        tx_by_account[str(tx.bank_account_id)].append(tx)

    for bank_account in bank_accounts:
        aid = str(bank_account.id)
        ledger_row = ledger_by_id.get(str(bank_account.ledger_account_id))
        ledger_balance = int(ledger_row["balance"]) if ledger_row else None
        if ledger_balance is not None:
            total_ledger_cash += ledger_balance
        account_txs = tx_by_account.get(aid, [])
        snapshots = [x for x in account_txs if x.balance is not None]
        latest = max(snapshots, key=lambda x: (x.booked_on, x.created_at)) if snapshots else None
        statement_balance = int(latest.balance) if latest else None
        if statement_balance is not None:
            accounts_with_statement_balance += 1
            total_statement_cash += statement_balance
        matched = 0
        for tx in account_txs:
            is_matched = bool(tx.movement_id and db.scalar(
                select(BankMovement.line_id).where(
                    BankMovement.company_id == company_id,
                    BankMovement.id == tx.movement_id
                )
            ))
            if is_matched:
                matched += 1
        unmatched = len(account_txs) - matched
        unmatched_count += unmatched
        difference = (statement_balance - ledger_balance) if statement_balance is not None and ledger_balance is not None else None
        statement_age_days = (today - latest.booked_on).days if latest else None
        account_rows.append({
            "bank_account_id": aid,
            "bank_name": bank_account.bank_name,
            "display_name": bank_account.display_name,
            "masked_account": bank_account.account_number_masked,
            "ledger_account_id": str(bank_account.ledger_account_id),
            "ledger_account_name": ledger_row["account"] if ledger_row else None,
            "ledger_balance": ledger_balance,
            "statement_balance": statement_balance,
            "statement_as_of": latest.booked_on.isoformat() if latest else None,
            "statement_age_days": statement_age_days,
            "balance_difference": difference,
            "transaction_count_12m": len(account_txs),
            "matched_transactions": matched,
            "unmatched_transactions": unmatched,
            "reconciliation_status": (
                "missing_statement_balance" if statement_balance is None else
                "stale_statement" if statement_age_days is not None and statement_age_days > 45 else
                "ledger_account_not_cash_equivalent" if ledger_balance is None else
                "balanced" if difference == 0 else "difference"
            )
        })

    # Monthly cash movements are based on imported bank transactions, not
    # journal postings; they are kept separate to avoid double counting.
    first_month_index = today.year * 12 + today.month - 1 - (months - 1)
    month_keys = []
    for offset in range(months):
        y, m0 = divmod(first_month_index + offset, 12)
        month_keys.append(f"{y:04d}-{m0+1:02d}")
    monthly = {key: {"month": key, "bank_inflows": 0, "bank_outflows": 0,
                     "net_bank_movement": 0, "transaction_count": 0} for key in month_keys}
    for tx in tx_rows:
        key = tx.booked_on.strftime("%Y-%m")
        if key not in monthly:
            continue
        row = monthly[key]
        row["transaction_count"] += 1
        if tx.amount > 0:
            row["bank_inflows"] += int(tx.amount)
        else:
            row["bank_outflows"] += abs(int(tx.amount))
        row["net_bank_movement"] += int(tx.amount)

    discrepancies = [x for x in account_rows if x["balance_difference"] not in (None, 0)]
    missing_snapshots = [x for x in account_rows if x["statement_balance"] is None]
    stale_snapshots = [x for x in account_rows if x["reconciliation_status"] == "stale_statement"]
    forecast_data = cash_forecast(company_id, months, 0.85, 0.95, db, user)
    return {
        "company_id": str(company_id),
        "generated_on": today.isoformat(),
        "currency_unit": "base_currency_unit",
        "basis": "latest_imported_bank_statement_snapshots_and_posted_ledger_cash_balances",
        "summary": {
            "active_bank_accounts": len(bank_accounts),
            "accounts_with_statement_balance": accounts_with_statement_balance,
            "statement_cash_total": total_statement_cash if accounts_with_statement_balance == len(bank_accounts) and bank_accounts else None,
            "statement_cash_partial_total": total_statement_cash if accounts_with_statement_balance else None,
            "posted_ledger_cash_total": total_ledger_cash,
            "statement_vs_ledger_difference": (
                total_statement_cash - total_ledger_cash if accounts_with_statement_balance else None
            ),
            "unmatched_transactions": unmatched_count,
            "accounts_with_balance_difference": len(discrepancies),
            "accounts_missing_statement_balance": len(missing_snapshots),
            "accounts_with_stale_statement": len(stale_snapshots),
        },
        "accounts": account_rows,
        "monthly_bank_activity": [monthly[k] for k in month_keys],
        "projected_liquidity": {
            "opening_cash": forecast_data["opening_cash"],
            "months": forecast_data["months"],
            "basis": forecast_data["basis"],
            "assumptions": forecast_data["assumptions"],
        },
        "reconciliation_findings": [
            {"bank_account_id": x["bank_account_id"], "account": x["display_name"],
             "difference": x["balance_difference"], "statement_as_of": x["statement_as_of"]}
            for x in discrepancies
        ],
        "limitations": [
            "گردش بانکی فقط شامل فایل‌هایی است که کاربر وارد کرده؛ اتصال زنده بانکی فعال نیست.",
            "مانده صورت‌حساب از آخرین تراکنش دارای balance واردشده خوانده می‌شود و ممکن است به‌روز نباشد.",
            "مانده دفترکل فقط از اسناد قطعی ثبت‌شده در حساب‌های نقد و معادل نقد استخراج می‌شود.",
            "گردش بانکی واردشده به‌تنهایی سند قطعی حسابداری محسوب نمی‌شود و جمع جریان بانکی با جریان دفترکل انجام نمی‌شود تا دوباره‌شماری رخ ندهد.",
            "این گزارش جایگزین صورت جریان وجوه نقد استاندارد یا تطبیق رسمی بانکی نیست."
        ]
    }


# ---------------------------------------------------------------------------
# Phase 10.1 — Business & Financial Advisor
# Deterministic calculations are performed by the backend. AI may explain these
# findings, but it is not allowed to invent financial figures or execute actions.
# ---------------------------------------------------------------------------
class ScenarioIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    months: int = Field(default=6, ge=1, le=12)
    revenue_growth_percent: float = Field(default=0, ge=-90, le=300)
    expense_growth_percent: float = Field(default=0, ge=-90, le=300)
    collection_rate: float = Field(default=0.85, ge=0, le=1)
    payment_rate: float = Field(default=0.95, ge=0, le=1)


@router.get("/advisor")
def business_financial_advisor(company_id: UUID, db: Db, user: CurrentUser):
    """Return evidence-backed, rule-based recommendations for the active company."""
    access(db, company_id, user)
    perf = financial_performance(company_id, 12, db, user)
    arap = receivables_payables(company_id, db, user)
    alerts_data = financial_alerts(company_id, db, user)
    forecast = cash_forecast(company_id, 6, 0.85, 0.95, db, user)
    totals = perf["totals"]
    recommendations = []

    def add(code, priority, title, finding, action, evidence, impact="قابل برآورد پس از بررسی داده‌های تکمیلی"):
        recommendations.append({
            "id": code, "priority": priority, "title": title,
            "finding": finding, "recommended_action": action,
            "evidence": evidence, "estimated_impact": impact,
            "confidence": "medium" if evidence else "low",
            "requires_approval": True,
        })

    overdue_receivables = sum(row["outstanding"] for row in arap["invoices"]
        if row["direction"] == "sale" and row["days_overdue"] > 0)
    if overdue_receivables:
        add("collections", "high", "برنامه پیگیری مطالبات سررسیدگذشته",
            f"{overdue_receivables:,} واحد پولی از مطالبات شرکت سررسید گذشته است.",
            "مطالبات را بر اساس مبلغ و مدت تأخیر اولویت‌بندی کنید؛ برای مبالغ بزرگ برنامه تماس و زمان‌بندی تسویه تعیین کنید.",
            [{"metric": "overdue_receivables", "value": overdue_receivables}],
            "بهبود نقدینگی از مسیر تسریع وصول؛ مقدار دقیق وابسته به نرخ وصول است.")
    if totals["revenue"] > 0 and totals["expense"] > totals["revenue"]:
        add("cost_control", "high", "بازبینی ساختار هزینه‌ها",
            "هزینه‌های ثبت‌شده در بازه تحلیل از درآمد ثبت‌شده بیشتر است.",
            "هزینه‌ها را به ثابت/متغیر و ضروری/قابل‌تعویق تفکیک کنید و برای سه گروه پرهزینه برنامه کنترل تعریف کنید.",
            [{"metric": "revenue", "value": totals["revenue"]},
             {"metric": "expense", "value": totals["expense"]},
             {"metric": "operating_result", "value": totals["operating_result"]}])
    if totals.get("profit_margin_percent") is not None and 0 <= totals["profit_margin_percent"] < 10:
        add("margin_review", "medium", "بررسی حاشیه سود",
            f"حاشیه نتیجه عملیاتی ثبت‌شده {totals['profit_margin_percent']}٪ است.",
            "قیمت‌گذاری، تخفیف‌ها، هزینه تأمین و هزینه ارائه خدمت را به تفکیک محصول/قرارداد بررسی کنید.",
            [{"metric": "profit_margin_percent", "value": totals["profit_margin_percent"]}],
            "افزایش حاشیه سود؛ مقدار نیازمند تحلیل بهای تمام‌شده و قیمت فروش است.")
    concentration = next((a for a in alerts_data["alerts"] if a["type"] == "receivable_concentration"), None)
    if concentration:
        add("customer_concentration", "medium", "کاهش تمرکز مطالبات روی مشتری",
            concentration["description"],
            "سقف اعتبار مشتریان بزرگ را بازبینی کنید و برای قراردادهای جدید پیش‌پرداخت یا پرداخت مرحله‌ای در نظر بگیرید.",
            [{"metric": "largest_customer_receivable", "value": concentration.get("amount")}])
    if any(x["risk"] in {"warning", "critical"} for x in forecast["months"]):
        risky = [x for x in forecast["months"] if x["risk"] in {"warning", "critical"}]
        add("cash_buffer", "high" if any(x["risk"] == "critical" for x in risky) else "medium",
            "تقویت ذخیره نقدینگی",
            "سناریوی فعلی جریان نقدی در بخشی از دوره با سطح هشدار یا کسری مواجه می‌شود.",
            "پرداخت‌های غیرضروری را زمان‌بندی مجدد کنید، وصول مطالبات را جلو بیندازید و حداقل مانده نقدی هدف تعیین کنید.",
            [{"metric": "risky_months", "value": [x["month"] for x in risky]},
             {"metric": "projected_closing_cash", "value": [x["projected_closing_cash"] for x in risky]}])
    decline = next((a for a in alerts_data["alerts"] if a["type"] == "revenue_decline"), None)
    if decline:
        add("revenue_decline", "medium", "بررسی افت درآمد",
            decline["description"],
            "افت را به تفکیک مشتری، محصول/خدمت و کانال فروش بررسی کنید و برای فرصت‌های ازدست‌رفته برنامه بازفعال‌سازی بچینید.",
            [{"metric": "latest_month_revenue", "value": decline.get("amount")}])
    if not recommendations:
        add("data_quality", "low", "تکمیل داده برای پیشنهادهای دقیق‌تر",
            "با داده‌های قطعی موجود، هشدار پرریسک مشخصی شناسایی نشد.",
            "ثبت منظم فاکتورها، هزینه‌ها، سررسیدها و تفکیک درآمد/هزینه به محصول یا پروژه را ادامه دهید.",
            [{"metric": "posted_revenue", "value": totals["revenue"]},
             {"metric": "posted_expense", "value": totals["expense"]}],
            "کیفیت تحلیل و قابلیت سناریوسازی بهبود می‌یابد.")
    # Phase 10.3: enrich advice with actual imported bank activity and reconciliation.
    liquidity = comprehensive_liquidity_report(company_id, 6, db, user)
    liquidity_summary = liquidity["summary"]
    if liquidity_summary["accounts_with_balance_difference"]:
        diffs = liquidity["reconciliation_findings"]
        add("bank_reconciliation", "high", "بررسی مغایرت مانده بانک و دفترکل",
            f"برای {len(diffs)} حساب بانکی، مانده آخرین صورت‌حساب واردشده با مانده دفترکل تفاوت دارد.",
            "صورت‌حساب بانکی و گردش دفترکل را به تفکیک حساب و تاریخ بررسی کنید؛ کارمزد، تراکنش ثبت‌نشده یا ورود ناقص فایل را کنترل کنید.",
            [{"metric": "account_differences", "value": diffs}],
            "کاهش خطای گزارش نقدینگی و افزایش قابلیت اتکای مانده حساب‌ها.")
    if liquidity_summary["unmatched_transactions"]:
        add("unmatched_bank_transactions", "medium", "تکمیل تطبیق تراکنش‌های بانکی",
            f'{liquidity_summary["unmatched_transactions"]} تراکنش واردشده هنوز به سند قطعی دفترکل تطبیق نشده‌اند.',
            "تراکنش‌ها را بر اساس مبلغ، تاریخ و شرح بررسی و موارد معتبر را با سند حسابداری متناظر تطبیق دهید.",
            [{"metric": "unmatched_transactions", "value": liquidity_summary["unmatched_transactions"]}],
            "کامل‌تر شدن تطبیق بانکی و کاهش اقلام باز.")
    projected_risks = [m for m in liquidity["projected_liquidity"]["months"] if m["risk"] in {"warning", "critical"}]
    if projected_risks:
        add("bank_aware_liquidity_risk", "high" if any(m["risk"] == "critical" for m in projected_risks) else "medium",
            "برنامه‌ریزی نقدینگی با توجه به مانده دفترکل و تعهدات",
            f'بر اساس مانده نقد دفترکل و فاکتورهای باز، در {len(projected_risks)} ماه آینده سطح هشدار نقدینگی دیده می‌شود.',
            "تاریخ پرداخت‌های قابل مذاکره را بازبینی کنید، وصول مطالبات را جلو بیندازید و مانده حداقلی عملیاتی تعیین کنید.",
            [{"metric": "risk_months", "value": [m["month"] for m in projected_risks]},
             {"metric": "projected_closing_cash", "value": [m["projected_closing_cash"] for m in projected_risks]},
             {"metric": "bank_unmatched_transactions", "value": liquidity_summary["unmatched_transactions"]}],
            "کاهش احتمال کسری نقدینگی؛ نتیجه به تحقق وصول و پرداخت‌ها وابسته است.")
    if liquidity_summary["accounts_with_stale_statement"]:
        add("stale_bank_statement", "medium", "به‌روزرسانی صورت‌حساب‌های بانکی قدیمی",
            f'{liquidity_summary["accounts_with_stale_statement"]} حساب، آخرین مانده واردشده قدیمی‌تر از ۴۵ روز است.',
            "برای این حساب‌ها گردش جدید دریافت و وارد کنید؛ تصمیم نقدینگی را بر مبنای مانده قدیمی نگیرید.",
            [{"metric": "stale_accounts", "value": liquidity_summary["accounts_with_stale_statement"]}])
    if liquidity_summary["active_bank_accounts"] and not liquidity_summary["accounts_with_statement_balance"]:
        add("bank_statement_freshness", "low", "به‌روزرسانی گردش حساب بانکی",
            "حساب بانکی فعال وجود دارد اما در تراکنش‌های واردشده مانده صورت‌حساب قابل استخراج نیست.",
            "فایل گردش حساب جدید را همراه ستون balance وارد کنید تا مقایسه مانده بانکی با دفترکل امکان‌پذیر شود.",
            [{"metric": "active_bank_accounts", "value": liquidity_summary["active_bank_accounts"]}])
    recommendations.sort(key=lambda x: {"high": 0, "medium": 1, "low": 2}[x["priority"]])
    return {
        "company_id": str(company_id), "generated_on": date.today().isoformat(),
        "basis": "posted_journal_entries_open_invoices_and_rule_based_alerts",
        "recommendations": recommendations,
        "summary": {"count": len(recommendations),
                    "high_priority": sum(x["priority"] == "high" for x in recommendations),
                    "revenue": totals["revenue"], "expense": totals["expense"],
                    "operating_result": totals["operating_result"],
                    "receivables": arap["totals"]["receivables"],
                    "payables": arap["totals"]["payables"],
                    "bank_statement_cash": liquidity_summary["statement_cash_total"],
                    "unmatched_bank_transactions": liquidity_summary["unmatched_transactions"],
                    "bank_balance_differences": liquidity_summary["accounts_with_balance_difference"]},
        "limitations": [
            "پیشنهادها مبتنی بر قواعد و داده‌های ثبت‌شده‌اند و جایگزین تصمیم مدیر یا مشاور مالی نیستند.",
            "داده‌های خارج از سیستم، بودجه، حقوق، مالیات و تعهدات ثبت‌نشده در تحلیل لحاظ نمی‌شوند.",
            "اثر مالی پیشنهادها تضمین‌شده نیست و قبل از اجرا باید توسط کاربر بررسی شود."
        ]
    }


@router.post("/scenario")
def business_scenario(company_id: UUID, payload: ScenarioIn, db: Db, user: CurrentUser):
    """Compare a transparent what-if scenario with the posted-ledger baseline."""
    access(db, company_id, user)
    perf = financial_performance(company_id, max(3, min(36, payload.months)), db, user)
    base_rev = int(perf["totals"]["revenue"])
    base_exp = int(perf["totals"]["expense"])
    rev_factor = 1 + payload.revenue_growth_percent / 100
    exp_factor = 1 + payload.expense_growth_percent / 100
    scenario_rev = round(base_rev * rev_factor)
    scenario_exp = round(base_exp * exp_factor)
    base_result = base_rev - base_exp
    scenario_result = scenario_rev - scenario_exp
    forecast = cash_forecast(company_id, payload.months, payload.collection_rate,
                             payload.payment_rate, db, user)
    opening = int(forecast["opening_cash"])
    months = []
    running = opening
    for item in forecast["months"]:
        # Apply growth assumptions to known invoice flows only; no unbilled
        # revenue or non-invoice operating costs are fabricated.
        inflows = round(item["expected_collections"] * rev_factor)
        outflows = round(item["expected_payments"] * exp_factor)
        net = inflows - outflows
        running += net
        months.append({"month": item["month"], "expected_collections": inflows,
                       "expected_payments": outflows, "net_flow": net,
                       "projected_closing_cash": running,
                       "risk": "critical" if running < 0 else
                               "warning" if running < opening * 0.25 else "normal"})
    return {
        "company_id": str(company_id), "scenario": payload.model_dump(),
        "baseline": {"revenue": base_rev, "expense": base_exp,
                     "operating_result": base_result},
        "projected": {"revenue": scenario_rev, "expense": scenario_exp,
                      "operating_result": scenario_result,
                      "result_change": scenario_result - base_result},
        "cash_flow": {"opening_cash": opening, "months": months},
        "method": "scenario multipliers applied to posted-ledger totals and known posted-invoice cash flows",
        "limitations": [
            "درصد رشد درآمد و هزینه فرض کاربر است، نه پیش‌بینی مدل آماری.",
            "تغییر جریان نقدی فقط روی وصول/پرداخت فاکتورهای ثبت‌شده اعمال می‌شود.",
            "حقوق، مالیات، هزینه‌های تکرارشونده، فروش ثبت‌نشده و سرمایه‌گذاری خارج از سیستم لحاظ نشده‌اند."
        ]
    }
