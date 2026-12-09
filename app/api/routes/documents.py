"""OCR intake and human-reviewed accounting draft creation."""
import hashlib, json, os, re, shutil, subprocess, tempfile
from datetime import datetime, timezone, date
from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.api.deps import get_current_user, get_db
from app.api.routes.financial import access
from app.models.document_intelligence import OCRDocument
from app.models.identity import User, Company
from app.models.ledger_control import AuditEvent
from app.services import finance
from app.services.finance import Posting

router = APIRouter(prefix="/api/v1/companies/{company_id}/documents", tags=["OCR & Document Intelligence"])
Db = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
MAX_BYTES = 8 * 1024 * 1024
MIME_MAGIC = {
    "image/jpeg": (b"\xff\xd8\xff",),
    "image/png": (b"\x89PNG\r\n\x1a\n",),
    "image/webp": (b"RIFF",),
}

def _digits(s: str) -> str:
    return s.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))

def _ocr(data: bytes, mime: str) -> tuple[str, str | None]:
    binary = shutil.which("tesseract")
    if not binary:
        return "", "Tesseract نصب نیست؛ تصویر ذخیره شد اما OCR اجرا نشد."
    suffix = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}[mime]
    path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(data); path = tmp.name
        proc = subprocess.run([binary, path, "stdout", "-l", "fas+eng", "--psm", "6"],
            capture_output=True, text=True, timeout=45, check=False)
        if proc.returncode != 0:
            proc = subprocess.run([binary, path, "stdout", "-l", "eng", "--psm", "6"],
                capture_output=True, text=True, timeout=45, check=False)
        if proc.returncode != 0:
            return "", "استخراج متن با Tesseract ناموفق بود."
        return proc.stdout.strip()[:100000], None
    except subprocess.TimeoutExpired:
        return "", "زمان OCR به پایان رسید."
    finally:
        if path and os.path.exists(path): os.unlink(path)

def _extract(text: str) -> dict:
    normalized = _digits(text)
    amounts = []
    for m in re.finditer(r"(?<!\d)(\d[\d,٬٫.]{2,})(?!\d)", normalized):
        raw = m.group(1).replace(",", "").replace("٬", "").replace("٫", ".")
        try:
            value = int(float(raw))
            if value > 0: amounts.append(value)
        except ValueError:
            pass
    date_match = re.search(r"(?<!\d)(13\d{2}|14\d{2}|20\d{2})[/.-](0?[1-9]|1[0-2])[/.-]([0-2]?\d|3[01])(?!\d)", normalized)
    invoice_match = re.search(r"(?:شماره\s*(?:فاکتور|رسید)|invoice\s*(?:no|number)?|رسید\s*شماره)\s*[:：#-]?\s*([\w/-]{2,40})", normalized, re.I)
    return {
        "document_date": date_match.group(0) if date_match else None,
        "document_number": invoice_match.group(1) if invoice_match else None,
        "amount_candidates": sorted(set(amounts), reverse=True)[:10],
        "currency": "unknown",
        "counterparty_candidate": None,
        "confidence": "low" if not normalized.strip() else "review_required",
        "review_notes": ["مقادیر استخراج‌شده پیشنهادی‌اند و ممکن است OCR اشتباه خوانده باشد.",
                         "واحد پول، نام طرف حساب و مبلغ نهایی باید توسط کاربر بررسی شوند."]
    }

class ReviewLine(BaseModel):
    model_config = ConfigDict(extra="forbid")
    account_id: UUID
    debit: int = Field(default=0, ge=0, le=9_000_000_000_000_000)
    credit: int = Field(default=0, ge=0, le=9_000_000_000_000_000)
    description: str = Field(default="", max_length=240)
    contact_id: UUID | None = None
    project_id: UUID | None = None
    cost_center_id: UUID | None = None
    contract_id: UUID | None = None

class ReviewPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    decision: str = Field(pattern="^(approve|reject)$")
    entry_date: str | None = None
    description: str | None = Field(default=None, max_length=500)
    lines: list[ReviewLine] = Field(default_factory=list, max_length=200)

def _out(row):
    return {"id": str(row.id), "title": row.title, "file_name": row.file_name,
        "content_type": row.content_type, "file_size": row.file_size,
        "ocr_text": row.ocr_text, "extracted_data": row.extracted_data,
        "status": row.status, "journal_entry_id": str(row.journal_entry_id) if row.journal_entry_id else None,
        "created_at": row.created_at, "reviewed_at": row.reviewed_at}

@router.post("/ocr", status_code=201)
async def upload_document(company_id: UUID, db: Db, user: CurrentUser,
    file: UploadFile = File(...), title: str = Form(default="سند اسکن‌شده")):
    role = access(db, company_id, user)
    if role not in {"owner", "admin", "accountant"}:
        raise HTTPException(403, "مجوز بارگذاری سند را ندارید.")
    mime = (file.content_type or "").lower()
    if mime not in MIME_MAGIC:
        raise HTTPException(415, "فقط تصویر JPEG، PNG یا WEBP پذیرفته می‌شود.")
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "حداکثر حجم فایل ۸ مگابایت است.")
    if not any(data.startswith(prefix) for prefix in MIME_MAGIC[mime]):
        raise HTTPException(415, "محتوای فایل با نوع تصویر اعلام‌شده مطابقت ندارد.")
    digest = hashlib.sha256(data).hexdigest()
    duplicate = db.scalar(select(OCRDocument).where(
        OCRDocument.company_id == company_id, OCRDocument.file_sha256 == digest))
    if duplicate:
        return {**_out(duplicate), "duplicate": True}
    text, ocr_error = _ocr(data, mime)
    row = OCRDocument(company_id=company_id, uploaded_by=user.id,
        title=title.strip()[:240] or "سند اسکن‌شده",
        content_type=mime, file_name=(file.filename or "upload")[:240],
        file_sha256=digest, file_bytes=data, file_size=len(data),
        ocr_text=text, extracted_data=_extract(text),
        status="needs_review" if text else "ocr_pending")
    db.add(row); db.flush()
    db.add(AuditEvent(company_id=company_id, actor_id=user.id,
        action="ocr_document_uploaded", entity="ocr_document", entity_id=str(row.id),
        details={"sha256": digest, "size": len(data), "ocr_available": bool(text)}))
    db.commit(); db.refresh(row)
    return {**_out(row), "duplicate": False, "ocr_error": ocr_error,
            "next_step": "اطلاعات استخراج‌شده را بررسی کنید؛ برای ساخت سند حسابداری، ردیف‌های بدهکار و بستانکار را در مرحله بازبینی ارسال کنید."}

@router.get("")
def list_documents(company_id: UUID, db: Db, user: CurrentUser):
    access(db, company_id, user)
    rows = db.scalars(select(OCRDocument).where(OCRDocument.company_id == company_id)
        .order_by(OCRDocument.created_at.desc()).limit(100)).all()
    return [_out(r) for r in rows]

@router.get("/{document_id}")
def document_detail(company_id: UUID, document_id: UUID, db: Db, user: CurrentUser):
    access(db, company_id, user)
    row = db.scalar(select(OCRDocument).where(OCRDocument.company_id == company_id,
        OCRDocument.id == document_id))
    if row is None: raise HTTPException(404, "سند پیدا نشد.")
    return _out(row)

@router.get("/{document_id}/image")
def document_image(company_id: UUID, document_id: UUID, db: Db, user: CurrentUser):
    access(db, company_id, user)
    row = db.scalar(select(OCRDocument).where(
        OCRDocument.company_id == company_id, OCRDocument.id == document_id))
    if row is None:
        raise HTTPException(404, "سند پیدا نشد.")
    return Response(content=row.file_bytes, media_type=row.content_type,
        headers={"Content-Disposition": "inline", "X-Content-Type-Options": "nosniff"})

@router.post("/{document_id}/review")
def review_document(company_id: UUID, document_id: UUID, payload: ReviewPayload, db: Db, user: CurrentUser):
    role = access(db, company_id, user)
    if role not in {"owner", "admin", "accountant"}:
        raise HTTPException(403, "مجوز بازبینی سند را ندارید.")
    row = db.scalar(select(OCRDocument).where(OCRDocument.company_id == company_id,
        OCRDocument.id == document_id).with_for_update())
    if row is None: raise HTTPException(404, "سند پیدا نشد.")
    if row.status in {"approved", "rejected"}:
        raise HTTPException(409, "این سند قبلاً بررسی شده است.")
    if payload.decision == "reject":
        row.status = "rejected"
        row.reviewed_by = user.id; row.reviewed_at = datetime.now(timezone.utc)
        db.add(AuditEvent(company_id=company_id, actor_id=user.id,
            action="ocr_document_rejected", entity="ocr_document", entity_id=str(row.id),
            details={"sha256": row.file_sha256}))
        db.commit(); db.refresh(row)
        return _out(row)
    if len(payload.lines) < 2:
        raise HTTPException(422, "برای تأیید و ساخت پیش‌نویس، حداقل دو ردیف حسابداری لازم است.")
    if sum(x.debit for x in payload.lines) != sum(x.credit for x in payload.lines):
        raise HTTPException(422, "جمع بدهکار و بستانکار برابر نیست.")
    if not payload.entry_date or not payload.description:
        raise HTTPException(422, "تاریخ و شرح سند حسابداری الزامی است.")
    try:
        postings = [Posting(account=x.account_id, debit=x.debit, credit=x.credit,
            name=x.description, contact=x.contact_id, project=x.project_id,
            cost_center=x.cost_center_id, contract=x.contract_id) for x in payload.lines]
        # create_journal validates company-scoped accounts and writes only a draft.
        entry = finance.create_journal(db, company_id, user.id, payload.entry_date,
            payload.description, postings, source="ocr_document",
            source_id=row.id, operation_id=row.id, post=False)
    except (finance.FinanceError, ValueError) as exc:
        db.rollback()
        raise HTTPException(422, str(exc)) from exc
    row.status = "approved"; row.reviewed_by = user.id
    row.reviewed_at = datetime.now(timezone.utc); row.journal_entry_id = entry.id
    db.add(AuditEvent(company_id=company_id, actor_id=user.id,
        action="ocr_document_approved", entity="ocr_document", entity_id=str(row.id),
        details={"journal_entry_id": str(entry.id), "status": "draft"}))
    db.commit(); db.refresh(row)
    return {**_out(row), "journal_entry": {"id": str(entry.id),
        "entry_number": entry.entry_number, "status": entry.status,
        "message": "پیش‌نویس ساخته شد؛ ثبت قطعی نیازمند گردش کار مستقل حسابداری است."}}
