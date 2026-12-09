from urllib.parse import unquote, urlsplit

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError

from app.api.routes import auth, companies
from app.core.config import settings
from app.schemas.identity import LoginRequest, UserRegister
from app.services import account_recovery
from app.web.common import (
    AUTH_COOKIE,
    COMPANY_COOKIE,
    Db,
    Form,
    current_user,
    redirect,
    render,
    set_private_cookie,
)

router = APIRouter(include_in_schema=False)


def destination(value):
    value = str(value or "/dashboard")
    decoded = unquote(value)
    try:
        path = urlsplit(decoded).path
    except ValueError:
        return "/dashboard"
    if (
        len(value) <= 1500
        and decoded.startswith("/")
        and path.startswith("/")
        and not decoded.startswith("//")
        and "\\" not in decoded
        and not any(ord(c) < 32 for c in decoded)
        and not path.startswith(
            ("/login", "/register", "/api/", "/reset-password", "/forgot-password")
        )
    ):
        return value
    return "/dashboard"


def page(
    request,
    mode,
    *,
    error=None,
    status=200,
    email="",
    name="",
    next_url=None,
    **context,
):
    return render(
        request,
        "auth.html",
        "ورود به حساب‌یار" if mode == "login" else "ایجاد حساب کاربری",
        mode=mode,
        error=error,
        status_code=status,
        email=email,
        name=name,
        next_url=destination(next_url or request.query_params.get("next")),
        **context,
    )


@router.get("/login")
@router.get("/register")
def entry(request: Request, db: Db):
    if user := current_user(request, db):
        return redirect(
            destination(request.query_params.get("next"))
            if companies.list_my_companies(db, user)
            else "/setup"
        )
    response = page(
        request,
        "register" if request.url.path == "/register" else "login",
        password_changed=request.query_params.get("password_changed") == "1",
    )
    if request.cookies.get(AUTH_COOKIE):
        response.delete_cookie(AUTH_COOKIE)
        response.delete_cookie(COMPANY_COOKIE)
    return response


@router.post("/login")
@router.post("/register")
def authenticate(request: Request, db: Db, form: Form):
    mode = "register" if request.url.path == "/register" else "login"
    email = str(form.get("email", ""))
    name = str(form.get("full_name", ""))
    try:
        if mode == "register":
            user, token = auth.create_registered_user(
                UserRegister(
                    email=email, password=form.get("password"), full_name=name
                ),
                db,
            )
        else:
            user, token = auth.authenticate_user(
                LoginRequest(email=email, password=form.get("password")),
                db,
                request=request,
            )
        orgs = companies.list_my_companies(db, user)
        response = redirect(destination(form.get("next")) if orgs else "/setup")
        set_private_cookie(
            response, request, AUTH_COOKIE, token.access_token, token.expires_in
        )
        if orgs:
            auth.bind_active_company(orgs[0].id, user, token.access_token, db)
            set_private_cookie(
                response, request, COMPANY_COOKIE, str(orgs[0].id), token.expires_in
            )
        else:
            response.delete_cookie(COMPANY_COOKIE)
        return response
    except ValidationError:
        return page(
            request,
            mode,
            error="نام، ایمیل و رمز را بررسی کنید. رمز ثبت‌نام باید دست‌کم ۱۲ نویسه داشته باشد.",
            status=422,
            email=email,
            name=name,
            next_url=form.get("next"),
        )
    except HTTPException as e:
        return page(
            request,
            mode,
            error=e.detail,
            status=e.status_code,
            email=email,
            name=name,
            next_url=form.get("next"),
        )
    except OperationalError:
        db.rollback()
        return page(
            request,
            mode,
            error="اتصال به پایگاه داده برقرار نیست. اجرای Docker را بررسی کنید.",
            status=503,
            email=email,
            name=name,
            next_url=form.get("next"),
        )


@router.post("/logout")
def logout(request: Request, db: Db, form: Form):
    response = redirect("/login")
    auth.logout(request, response, db)
    return response


@router.get("/forgot-password")
def forgot_page(request: Request):
    return recovery_page(request, "forgot")


@router.post("/forgot-password")
def request_recovery(request: Request, db: Db, form: Form, tasks: BackgroundTasks):
    email = str(form.get("email", "")).strip().lower()
    peer = request.client.host if request.client else "unknown"
    if (
        settings.mail_enabled
        and 5 <= len(email) <= 320
        and email.count("@") == 1
        and not any(c.isspace() for c in email)
        and account_recovery.allow_request(db, "reset-ip", peer, 30)
        and account_recovery.allow_request(db, "reset-email", email, 3)
    ):
        tasks.add_task(account_recovery.deliver_reset, email)
    return recovery_page(
        request,
        "forgot",
        notice="اگر این ایمیل برای یک حساب فعال ثبت شده باشد، پیوند بازیابی ارسال می‌شود.",
    )


@router.get("/reset-password")
def reset_page(request: Request):
    return recovery_page(
        request, "reset", reset_token=request.query_params.get("token", "")[:128]
    )


@router.post("/reset-password")
def finish_recovery(request: Request, db: Db, form: Form):
    token = str(form.get("token", ""))
    password = str(form.get("password", ""))
    peer = request.client.host if request.client else "unknown"
    if not account_recovery.allow_request(db, "reset-submit", peer, 40):
        return recovery_page(
            request,
            "reset",
            error="تلاش‌ها زیاد بوده است. بعداً دوباره امتحان کنید.",
            status=429,
        )
    if password != form.get("confirm") or not 12 <= len(password) <= 128:
        return recovery_page(
            request,
            "reset",
            reset_token=token[:128],
            error="دو رمز باید یکسان و ۱۲ تا ۱۲۸ نویسه باشند.",
            status=422,
        )
    if not account_recovery.reset_password(db, token, password):
        return recovery_page(
            request,
            "reset",
            error="پیوند معتبر نیست یا منقضی شده است. پیوند جدید بگیرید.",
            status=422,
        )
    response = redirect("/login?password_changed=1")
    auth.logout(request, response, db)
    return response


def recovery_page(request, mode, *, status=200, **values):
    return render(
        request,
        "account_recovery.html",
        "بازیابی حساب",
        mode=mode,
        mail_enabled=settings.mail_enabled,
        support_email=settings.support_email,
        status_code=status,
        **values,
    )


@router.get("/settings/security")
def account_security(request: Request, db: Db):
    user = current_user(request, db)
    if not user:
        return redirect("/login?next=/settings/security")
    return security_page(request, db, user)


def security_page(request, db, user, error=None):
    from app.web.finance_context import resolve_workspace

    workspace = resolve_workspace(request, db)
    return render(
        request,
        "account_security.html",
        "امنیت حساب",
        user=user,
        organization=workspace.company if workspace else None,
        sessions=auth.sessions(request, user, db),
        error=error,
        notice="نشست‌های دیگر بسته شدند."
        if request.query_params.get("revoked")
        else None,
    )


@router.post("/settings/security")
def change_security(request: Request, db: Db, form: Form):
    user = current_user(request, db)
    if not user:
        return redirect("/login?next=/settings/security")
    if form.get("action") == "revoke":
        auth.revoke_other_sessions(request, user, db)
        return redirect("/settings/security?revoked=1")
    new = str(form.get("password", ""))
    if not account_recovery.allow_request(db, "change-password", str(user.id), 10):
        return security_page(
            request, db, user, "تلاش‌ها زیاد بوده است؛ بعداً دوباره امتحان کنید."
        )
    if new != form.get("confirm") or not account_recovery.change_password(
        db, user.id, str(form.get("old", "")), new
    ):
        db.rollback()
        return security_page(
            request,
            db,
            user,
            "رمز فعلی یا تطابق رمز جدید را بررسی کنید. رمز جدید باید ۱۲ تا ۱۲۸ نویسه باشد.",
        )
    response = redirect("/login?password_changed=1")
    auth.logout(request, response, db)
    return response
