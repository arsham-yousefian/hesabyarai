import csv, hashlib, re
from datetime import date
from io import StringIO
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.api.deps import get_current_user, get_db
from app.models.identity import User, Company, CompanyMember, Role
from app.models.accounting import Account
from app.models.banking import BankAccount, BankTransaction
from app.models.finance import BankMovement

router = APIRouter(prefix="/api/v1/companies/{company_id}/banking", tags=["Banking Hub"])
WRITERS={"owner","admin","accountant"}
def access(db: Session, company_id: UUID, user: User, write=False):
    row=db.execute(select(Role.name).select_from(CompanyMember).join(Company,Company.id==CompanyMember.company_id).outerjoin(Role,(Role.id==CompanyMember.role_id)&(Role.company_id==Company.id)).where(Company.id==company_id,Company.is_active.is_(True),CompanyMember.user_id==user.id,CompanyMember.status=="active")).one_or_none()
    if not row: raise HTTPException(404,"شرکت یا عضویت فعال پیدا نشد.")
    if row.name not in WRITERS|{"viewer"}: raise HTTPException(403,"نقش مالی معتبر نیست.")
    if write and row.name not in WRITERS: raise HTTPException(403,"دسترسی ثبت عملیات بانکی ندارید.")
    db.info["audit_actor"]=user.id
    return row.name
class BankAccountIn(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True)
    bank_name:str=Field(min_length=2,max_length=100)
    display_name:str=Field(min_length=2,max_length=120)
    account_number:str=Field(min_length=4,max_length=40)
    ledger_account_id:UUID
class ImportIn(BaseModel):
    csv_text:str=Field(min_length=1,max_length=500000)

def serialize_account(x):
    return {"id":str(x.id),"bank_name":x.bank_name,"display_name":x.display_name,"account_number_masked":x.account_number_masked,"ledger_account_id":str(x.ledger_account_id),"provider":x.provider,"connection_status":x.connection_status,"is_active":x.is_active}
@router.get("/accounts")
def list_accounts(company_id:UUID,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    access(db,company_id,user)
    rows=db.scalars(select(BankAccount).where(BankAccount.company_id==company_id).order_by(BankAccount.created_at.desc())).all()
    return [serialize_account(x) for x in rows]
@router.post("/accounts",status_code=201)
def create_account(company_id:UUID,payload:BankAccountIn,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    access(db,company_id,user,True)
    ledger=db.scalar(select(Account).where(Account.company_id==company_id,Account.id==payload.ledger_account_id,Account.is_active.is_(True),Account.is_group.is_(False)))
    if not ledger: raise HTTPException(422,"حساب معین/تفصیلی فعال برای اتصال انتخاب کنید.")
    digits=payload.account_number.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩","01234567890123456789"))
    digits=re.sub(r"\D","",digits)
    if len(digits)<4: raise HTTPException(422,"شماره حساب باید حداقل چهار رقم داشته باشد.")
    fingerprint=hashlib.sha256((str(company_id)+":"+digits).encode()).hexdigest()
    masked=("•"*max(0,len(digits)-4))+digits[-4:]
    obj=BankAccount(company_id=company_id,bank_name=payload.bank_name,display_name=payload.display_name,account_number_masked=masked,account_number_fingerprint=fingerprint,ledger_account_id=payload.ledger_account_id,provider="manual_csv",connection_status="manual_import")
    db.add(obj)
    try: db.commit()
    except Exception:
        db.rollback(); raise HTTPException(409,"این شماره حساب قبلاً برای شرکت ثبت شده است.")
    return serialize_account(obj)
@router.patch("/accounts/{bank_account_id}")
def update_account(company_id:UUID,bank_account_id:UUID,is_active:bool,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    access(db,company_id,user,True)
    obj=db.scalar(select(BankAccount).where(BankAccount.company_id==company_id,BankAccount.id==bank_account_id))
    if not obj: raise HTTPException(404,"حساب بانکی پیدا نشد.")
    obj.is_active=is_active; db.commit(); return serialize_account(obj)
@router.get("/transactions")
def transactions(company_id:UUID,bank_account_id:UUID|None=None,limit:int=Query(default=250,ge=1,le=1000),db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    access(db,company_id,user)
    q=select(BankTransaction).where(BankTransaction.company_id==company_id).order_by(BankTransaction.booked_on.desc(),BankTransaction.created_at.desc()).limit(limit)
    if bank_account_id: q=q.where(BankTransaction.bank_account_id==bank_account_id)
    return [{"id":str(x.id),"bank_account_id":str(x.bank_account_id),"movement_id":str(x.movement_id) if x.movement_id else None,"date":x.booked_on,"reference":x.external_reference,"description":x.description,"amount":x.amount,"balance":x.balance,"matched":bool(x.movement_id and db.scalar(select(BankMovement.line_id).where(BankMovement.company_id==company_id,BankMovement.id==x.movement_id)))} for x in db.scalars(q).all()]
@router.post("/accounts/{bank_account_id}/import",status_code=201)
def import_statement(company_id:UUID,bank_account_id:UUID,payload:ImportIn,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    access(db,company_id,user,True)
    account=db.scalar(select(BankAccount).where(BankAccount.company_id==company_id,BankAccount.id==bank_account_id,BankAccount.is_active.is_(True)))
    if not account: raise HTTPException(404,"حساب بانکی فعال پیدا نشد.")
    reader=csv.DictReader(StringIO(payload.csv_text.strip()),strict=True)
    required={"date","amount","reference"}
    if not required.issubset(set(reader.fieldnames or [])) or set(reader.fieldnames or [])-required-{"description","balance"}: raise HTTPException(422,"سرستون‌های لازم: date,amount,reference و سرستون‌های اختیاری: description,balance")
    imported=skipped=0
    try:
        for idx,row in enumerate(reader,1):
            if idx>5000: raise HTTPException(422,"حداکثر ۵۰۰۰ ردیف در هر بار مجاز است.")
            try:
                booked=date.fromisoformat((row.get("date") or "").strip()); amount=int((row.get("amount") or "").strip()); ref=(row.get("reference") or "").strip(); balance=int(row["balance"].strip()) if (row.get("balance") or "").strip() else None
            except Exception: raise HTTPException(422,f"تاریخ، مبلغ یا مانده در ردیف {idx} معتبر نیست.")
            if not ref or not amount or abs(amount)>9_000_000_000_000_000: raise HTTPException(422,f"شناسه و مبلغ ردیف {idx} معتبر نیست.")
            exists=db.scalar(select(BankTransaction.id).where(BankTransaction.company_id==company_id,BankTransaction.bank_account_id==bank_account_id,BankTransaction.external_reference==ref))
            if exists: skipped+=1; continue
            movement_ref=f"{bank_account_id.hex[:12]}:{hashlib.sha256(ref.encode()).hexdigest()[:48]}"
            movement=BankMovement(company_id=company_id,account_id=account.ledger_account_id,booked_on=booked,reference=movement_ref,amount=amount,created_by=user.id)
            db.add(movement); db.flush()
            tx=BankTransaction(company_id=company_id,bank_account_id=bank_account_id,movement_id=movement.id,booked_on=booked,external_reference=ref,description=(row.get("description") or "")[:400],amount=amount,balance=balance)
            db.add(tx); imported+=1
        db.commit()
    except HTTPException: db.rollback(); raise
    except Exception: db.rollback(); raise HTTPException(422,"فایل گردش حساب قابل پردازش نیست؛ شناسه تراکنش‌ها باید یکتا باشد.")
    return {"imported":imported,"duplicates_skipped":skipped,"provider":"manual_csv"}
