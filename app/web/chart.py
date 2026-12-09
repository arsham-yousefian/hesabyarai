from collections import defaultdict
from urllib.parse import urlencode

from fastapi import APIRouter, HTTPException, Request
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError

from app.api.routes import auth, chart, companies
from app.schemas.chart import AccountCreate, AccountUpdate, DefaultAccountUpdate
from app.schemas.identity import CompanyCreate, LoginRequest, UserRegister
from app.web.common import (
    AUTH_COOKIE,
    COMPANY_COOKIE,
    Db,
    Form,
    current_user,
    redirect,
    render,
    search_text,
    set_private_cookie,
    uuid_or_none,
)

router = APIRouter(prefix="/accounting/chart", include_in_schema=False)
PATH = "/accounting/chart"
TITLE = "کدینگ حساب‌ها"
TYPES = {
    "asset": "دارایی", "liability": "بدهی", "equity": "حقوق مالکانه",
    "revenue": "درآمد", "expense": "هزینه",
}
BALANCES = {"debit": "بدهکار", "credit": "بستانکار"}
LEVELS = {1: "کل", 2: "معین", 3: "تفصیلی"}
ROLES = {"owner": "مالک", "admin": "مدیر", "accountant": "حسابدار", "viewer": "مشاهده‌گر"}
MESSAGES = {
    "created": "حساب ایجاد شد.",
    "updated": "تغییر حساب ذخیره شد.",
    "default": "حساب پیش‌فرض تغییر کرد.",
    "seed": "الگوی پایه برای این شرکت اعمال شد.",
    "company": "شرکت ایجاد شد.",
}


def ordered_accounts(accounts):
    children = defaultdict(list)
    for account in sorted(accounts, key=lambda item: item.code):
        children[account.parent_id].append(account)
    result = []
    visited = set()

    def visit(account):
        if account.id in visited:
            return
        visited.add(account.id)
        result.append(account)
        for child in children[account.id]:
            visit(child)

    for account in children[None]:
        visit(account)
    for account in accounts:
        visit(account)
    return result


def chart_page(request, db, *, view=None, error=None, status_code=200, values=None):
    query = request.query_params
    view = view if view is not None else query
    mode = "register" if view.get("mode") == "register" else "login"
    tab = "defaults" if view.get("tab") == "defaults" else "accounts"
    account_data, company_list, selected, usage = None, [], None, []
    rows, target, parent, account_index = [], None, None, {}
    try:
        user = current_user(request, db)
        if not user:
            from app.web.auth_pages import page
            return page(request,mode,error=error,status=status_code)
        if user:
            company_list = companies.list_my_companies(db, user)
            requested = view.get("company")
            selected_id = uuid_or_none(requested or request.cookies.get(COMPANY_COOKIE))
            fallback = None if requested else next(iter(company_list), None)
            selected = next((org for org in company_list if org.id == selected_id), fallback)
            if requested and selected is None:
                error = error or "شرکت یا عضویت فعال پیدا نشد."
                status_code = 404
            if selected:
                account_data = chart.get_chart(selected.id, db, user)
                accounts = ordered_accounts(account_data.accounts)
                account_index = {account.id: account for account in accounts}
                text = search_text(query.get("q", ""))
                active = query.get("active") == "1"
                rows = [
                    item for item in accounts
                    if (item.is_active or not active) and text in search_text(f"{item.code} {item.name}")
                ]
                if account_data.can_manage:
                    target = account_index.get(uuid_or_none(view.get("edit")))
                    parent = account_index.get(uuid_or_none(view.get("parent")))
                eligible_accounts = defaultdict(list)
                for account in accounts:
                    if account.is_active and not account.is_group:
                        eligible_accounts[(account.account_type, account.normal_balance)].append(account)
                usage = [
                    (item, account_index.get(item.account_id), eligible_accounts[(item.account_type, item.normal_balance)])
                    for item in account_data.defaults
                ]
    except HTTPException as problem:
        error, status_code = problem.detail, problem.status_code
    except OperationalError:
        db.rollback()
        user = None
        error, status_code = "ارتباط با پایگاه داده برقرار نشد.", 503

    response = render(
        request, "chart.html", TITLE, status_code=status_code, organization=selected,
        user=user, company_list=company_list, company_choices=[(org.id, org.name) for org in company_list],
        chart=account_data, rows=rows, tab=tab, mode=mode,
        error=error, notice=MESSAGES.get(query.get("saved")), defaults=usage, target=target,
        parent=parent, creating=view.get("new") == "1", values=values or {}, types=TYPES,
        balances=BALANCES, levels=LEVELS, roles=ROLES,
    )
    if selected and request.cookies.get(COMPANY_COOKIE) != str(selected.id):
        auth.select_company(str(selected.id), request, response, user, db)
    return response


@router.get("")
def get_chart_page(request: Request, db: Db):
    if not current_user(request, db):
        return redirect("/login?next=/accounting/chart")
    return chart_page(request, db)


@router.post("/session")
def start_session(request: Request, form: Form, db: Db):
    new_user = form.get("mode") == "register"
    fields = {"email": form.get("email"), "password": form.get("password")}
    try:
        if new_user:
            payload = UserRegister(full_name=form.get("full_name"), **fields)
            _user, token = auth.create_registered_user(payload, db)
        else:
            _user, token = auth.authenticate_user(LoginRequest(**fields), db, request=request)
    except HTTPException as problem:
        return chart_page(request, db, view=form, error=problem.detail, status_code=problem.status_code)
    except ValidationError:
        return chart_page(request, db, view=form, error="ایمیل، نام یا رمز عبور را بررسی کنید.", status_code=422)
    except OperationalError:
        db.rollback()
        return chart_page(request, db, view=form, error="ارتباط با پایگاه داده برقرار نشد.", status_code=503)
    response = redirect(PATH)
    set_private_cookie(response, request, AUTH_COOKIE, token.access_token, token.expires_in)
    return response


@router.post("/logout")
def logout(request: Request, _: Form, db: Db):
    response = redirect(PATH)
    auth.logout(request, response, db)
    return response


@router.post("/change/{action}")
def change_chart(action: str, request: Request, form: Form, db: Db):
    company_id = uuid_or_none(form.get("company"))
    tab = "accounts"
    try:
        user = current_user(request, db)
        if user is None:
            return chart_page(request, db, error="برای تغییر کدینگ وارد حساب شوید.", status_code=401)
        if action == "company":
            company_id = companies.create_company(CompanyCreate(name=form.get("name"), currency_code=form.get("currency") or "IRR"), db, user).id
        else:
            if company_id is None:
                raise HTTPException(422, "ابتدا یک شرکت انتخاب کنید.")
            match action:
                case "seed":
                    chart.seed_chart(company_id, db, user)
                case "created":
                    payload = AccountCreate(
                        name=form.get("name"), code=form.get("code"), parent_id=form.get("parent") or None,
                        account_type=form.get("account_type") or None,
                        normal_balance=form.get("normal_balance") or None,
                        is_group=form.get("is_group") == "1" or not form.get("parent"),
                    )
                    chart.create_account(company_id, payload, db, user)
                case "updated":
                    account_id = uuid_or_none(form.get("account"))
                    if account_id is None:
                        raise HTTPException(422, "حساب معتبر نیست.")
                    active = form.get("is_active")
                    payload = AccountUpdate(name=form.get("name"), is_active=None if active is None else active == "1")
                    chart.update_account(company_id, account_id, payload, db, user)
                case "default":
                    tab = "defaults"
                    payload = DefaultAccountUpdate(account_id=form.get("account"))
                    chart.assign_default(company_id, str(form.get("purpose", "")), payload, db, user)
                case _:
                    raise HTTPException(404, "عملیات پیدا نشد.")
    except HTTPException as problem:
        db.rollback()
        return chart_page(request, db, view=form, values=form, error=problem.detail, status_code=problem.status_code)
    except ValidationError:
        db.rollback()
        return chart_page(request, db, view=form, values=form, error="نام، کد یا مشخصات حساب را بررسی کنید.", status_code=422)
    except OperationalError:
        db.rollback()
        return chart_page(request, db, view=form, error="ارتباط با پایگاه داده برقرار نشد.", status_code=503)
    return redirect(f"{PATH}?{urlencode({'company': company_id, 'tab': tab, 'saved': action})}")
