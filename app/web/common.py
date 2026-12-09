from pathlib import Path
from secrets import compare_digest, token_urlsafe
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from starlette.datastructures import FormData

from app.api.deps import get_current_user, get_db
from app.core.config import settings
from app.schemas.chart import LOCAL_DIGITS

ROOT = Path(__file__).parent
static_files = StaticFiles(directory=ROOT / "static")
templates = Jinja2Templates(directory=ROOT / "templates")
templates.env.policies["json.dumps_kwargs"] = {"sort_keys": True, "ensure_ascii": False}

SIDEBAR = (
    ("نمای کلی", (("/dashboard", "داشبورد"),)),
    (
        "عملیات مالی",
        (
            ("/accounting", "اسناد حسابداری"),
            ("/accounting/chart", "کدینگ حساب‌ها"),
            ("/sales", "فروش و فاکتورها"),
            ("/purchases", "خرید و تأمین‌کنندگان"),
            ("/expenses", "هزینه‌ها"),
            ("/income", "درآمدها"),
            ("/receivables", "دریافت و پرداخت"),
            ("/banking", "بانک و صندوق"),
        ),
    ),
    (
        "مدیریت و تحلیل",
        (
            ("/reports", "گزارش‌های مالی"),
            ("/ledger-control", "کنترل حسابداری"),
            ("/people", "مشتریان و اشخاص"),
            ("/assistant", "دستیار هوشمند"),
            ("/settings", "تنظیمات"),
        ),
    ),
)
FA_DIGITS = str.maketrans("0123456789,.", "۰۱۲۳۴۵۶۷۸۹٬٫")
AUTH_COOKIE = settings.auth_cookie_name
CSRF_COOKIE = "hesabyar_form_token"
COMPANY_COOKIE = "hesabyar_active_company"

Db = Annotated[Session, Depends(get_db)]


def format_fa(value):
    return format(value, ",").translate(FA_DIGITS)


def search_text(value):
    return str(value).strip().translate(LOCAL_DIGITS).casefold()


templates.env.filters["fa"] = format_fa


def render(request, page, title, *, status_code=200, **context):
    csrf = request.cookies.get(CSRF_COOKIE) or token_urlsafe(32)
    result = templates.TemplateResponse(
        request,
        page,
        {
            "title": title,
            "csrf": csrf,
            "sidebar": SIDEBAR,
            "demo_mode": settings.demo_mode,
            **context,
        },
        status_code=status_code,
    )
    if not request.cookies.get(CSRF_COOKIE):
        set_private_cookie(result, request, CSRF_COOKIE, csrf)
    result.headers["Cache-Control"] = "no-store"
    return result


def set_private_cookie(response, request, key, value, max_age=None):
    response.set_cookie(
        key,
        value,
        max_age=max_age,
        httponly=True,
        secure=(
            request.url.scheme == "https"
            or settings.auth_cookie_secure
            or settings.environment.lower() == "production"
        ),
        samesite="strict",
    )


def current_user(request, db):
    token = request.cookies.get(AUTH_COOKIE)
    if token is None:
        return None
    try:
        return get_current_user(
            request,
            HTTPAuthorizationCredentials(scheme="Bearer", credentials=token),
            db,
        )
    except HTTPException as error:
        if error.status_code != 401:
            raise
        return None


async def protected_form(request: Request) -> FormData:
    async with request.form(max_files=0, max_fields=2000) as data:
        token = data.get("csrf")
        cookie = request.cookies.get(CSRF_COOKIE)
        if (
            not isinstance(token, str)
            or not cookie
            or not compare_digest(token.encode(), cookie.encode())
        ):
            raise HTTPException(403, "نشست فرم معتبر نیست. صفحه را دوباره باز کنید.")
        # Demo entry starts/selects an isolated workspace. It does not submit
        # a financial operation to the company left in an older browser cookie.
        if request.url.path != "/try-demo":
            bound = data.get("workspace_company")
            selected = request.cookies.get(COMPANY_COOKIE)
            if bound and str(bound) != str(selected):
                raise HTTPException(
                    409,
                    "شرکت فعال تغییر کرده است. برای جلوگیری از ثبت در شرکت اشتباه، فرم را از نو باز کنید.",
                )
            if (
                selected
                and not bound
                and request.url.path
                not in {"/login", "/register", "/logout", "/accounting/chart/session",
                             "/forgot-password", "/reset-password", "/settings/security"}
            ):
                raise HTTPException(
                    409, "شناسهٔ شرکت فرم موجود نیست؛ صفحه را تازه کنید."
                )
        return FormData(data.multi_items())


Form = Annotated[FormData, Depends(protected_form)]


def uuid_or_none(value):
    try:
        return UUID(str(value))
    except ValueError:
        return None


def redirect(url):
    response = RedirectResponse(url, status_code=303)
    response.headers["Cache-Control"] = "no-store"
    return response
