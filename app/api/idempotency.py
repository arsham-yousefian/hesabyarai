"""A stable logical operation key prevents financial retries from creating duplicates."""

import hashlib
import json
import re
from uuid import UUID
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session
from app.api.deps import get_db, get_current_user
from app.models.identity import User


async def financial_mutation(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    db.info.pop("mutation", None)
    path = request.url.path
    relative = path.split("/finance/", 1)[-1]
    guarded = request.method == "POST" and (
        relative
        in {
            "documents",
            "payments",
            "expenses",
            "income",
            "invoices/sale",
            "invoices/purchase",
        }
        or path.endswith("/ledger/documents")
        or path.endswith("/ledger/opening")
    )
    if guarded:
        key = request.headers.get("Idempotency-Key", "")
        if not re.fullmatch(r"[A-Za-z0-9._:-]{8,120}", key):
            raise HTTPException(
                422,
                "برای ثبت مالی یک Idempotency-Key پایدار (۸ تا ۱۲۰ نویسه) ارسال کنید؛ در تلاش مجدد همان شناسه را نگه دارید.",
            )
        try:
            body = await request.json()
        except (ValueError, UnicodeDecodeError) as exc:
            raise HTTPException(422, "محتوای JSON معتبر نیست.") from exc
        digest = hashlib.sha256(
            json.dumps(
                {"body": body, "query": sorted(request.query_params.multi_items())},
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            ).encode()
        ).hexdigest()
        db.info["mutation"] = {
            "company": UUID(request.path_params["company_id"]),
            "key": key,
            "actor": user.id,
            "path": path,
            "hash": digest,
        }
    try:
        yield
    finally:
        db.info.pop("mutation", None)
