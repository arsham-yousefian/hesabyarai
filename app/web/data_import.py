from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import compare_digest
from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from starlette.datastructures import UploadFile

from app.core.config import settings
from app.services import data_migration
from app.services.finance import FinanceError
from app.web.common import COMPANY_COOKIE, CSRF_COOKIE, Db, redirect
from app.web.finance_context import resolve_workspace

router = APIRouter(include_in_schema=False)
PATH = "/data-import"


async def uploaded_workbook(request: Request):
    length = request.headers.get("content-length", "")
    if (
        not length.isascii()
        or not length.isdigit()
        or len(length) > 10
        or int(length) > data_migration.MAX_UPLOAD + 16_384
    ):
        raise HTTPException(413, "فایل Excel باید حداکثر ۲ مگابایت باشد.")
    async with request.form(max_files=1, max_fields=4, max_part_size=4096) as form:
        cookie = request.cookies.get(CSRF_COOKIE, "")
        token = form.get("csrf")
        if (
            not cookie
            or not isinstance(token, str)
            or not compare_digest(token.encode(), cookie.encode())
        ):
            raise HTTPException(403, "نشست فرم معتبر نیست؛ دوباره صفحه را باز کنید.")
        if request.cookies.get(COMPANY_COOKIE) != form.get("workspace_company"):
            raise HTTPException(409, "شرکت فعال تغییر کرده است؛ پیش‌نمایش جدید بگیرید.")
        file = form.get("file")
        if not isinstance(file, UploadFile) or not (
            file.filename or ""
        ).lower().endswith(".xlsx"):
            raise HTTPException(422, "فایل با پسوند XLSX را انتخاب کنید.")
        data = await file.read(data_migration.MAX_UPLOAD + 1)
        return data, str(form.get("proof", ""))


def show(ctx, request, **values):
    return ctx.show(request, "data_import.html", "ورود اطلاعات از Excel", **values)


@router.get(PATH)
def import_page(request: Request, db: Db):
    ctx = resolve_workspace(request, db)
    if not ctx:
        return redirect("/login?next=/data-import")
    if not ctx.can_post:
        raise HTTPException(403, "مدیر یا مالک شرکت می‌تواند اطلاعات را وارد کند.")
    return show(ctx, request)


@router.get(PATH + "/template")
def template():
    return Response(
        data_migration.export_template(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": 'attachment; filename="hesabyar-migration.xlsx"'
        },
    )


@router.post(PATH)
def process(
    request: Request, db: Db, upload: Annotated[tuple, Depends(uploaded_workbook)]
):
    ctx = resolve_workspace(request, db)
    if not ctx or not ctx.can_post:
        raise HTTPException(403, "مدیر یا مالک شرکت می‌تواند اطلاعات را وارد کند.")
    if request.cookies.get(COMPANY_COOKIE) != str(ctx.id):
        raise HTTPException(409, "شرکت فعال شناسایی نشد؛ پرونده را دوباره انتخاب کنید.")
    data, proof = upload
    claims = {
        "kind": "migration-preview",
        "company": str(ctx.id),
        "actor": str(ctx.user.id),
        "sha256": sha256(data).hexdigest(),
    }
    try:
        if proof:
            try:
                verified = jwt.decode(
                    proof,
                    settings.jwt_secret_key,
                    algorithms=["HS256"],
                    options={"require": ["exp"]},
                )
            except jwt.InvalidTokenError as error:
                raise FinanceError(
                    "پیش‌نمایش منقضی یا نامعتبر است؛ دوباره بررسی کنید."
                ) from error
            if any(verified.get(key) != value for key, value in claims.items()):
                raise FinanceError(
                    "فایل یا پرونده با پیش‌نمایش یکسان نیست؛ دوباره بررسی کنید."
                )
        rows = data_migration.read_workbook(data)
        summary, repeated = data_migration.import_workbook(ctx, rows, preview=not proof)
        if not proof:
            db.rollback()
        if repeated or proof:
            notice = (
                "این بسته پیش‌تر برای همین شرکت ثبت شده است."
                if repeated
                else "اطلاعات وارد شد. سندها در فهرست پیش‌نویس آمادهٔ بررسی‌اند."
            )
            return show(ctx, request, summary=summary, notice=notice)
        proof = jwt.encode(
            {**claims, "exp": datetime.now(UTC) + timedelta(minutes=15)},
            settings.jwt_secret_key,
            algorithm="HS256",
        )
        return show(ctx, request, summary=summary, proof=proof)
    except FinanceError as error:
        db.rollback()
        return show(ctx, request, error=str(error), status_code=422)
