"""Server-rendered previews built from the original sample data."""

import json
from collections import OrderedDict
from copy import deepcopy
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from threading import Lock
from urllib.parse import urlencode

from fastapi import APIRouter, HTTPException, Request

from app.web.common import (
    CSRF_COOKIE,
    ROOT,
    Form,
    format_fa,
    redirect,
    render,
    search_text,
)
from app.web.dashboard_panels import PERIODS as DASHBOARD_PERIODS
from app.web.dashboard_panels import period_from, status_panel, trend_geometry

router = APIRouter(include_in_schema=False)
DEMO = json.loads((ROOT / "demo_data.json").read_text(encoding="utf-8"))
PREVIEWS = ("accounting", "sales", "purchases", "people", "expenses", "income", "banking")
PROMPTS = (
    "خلاصه وضعیت مالی شرکت را ارائه کن",
    "هزینه‌های غیرعادی را پیدا کن",
    "مطالبات سررسیدگذشته را فهرست کن",
    "مغایرت‌های بانکی را توضیح بده",
    "روند درآمد و هزینه را مقایسه کن",
)
ASSISTANT_REPLY = "دستیار در محیط نمایشی است. گزارش مرتبط را از منو باز کنید تا نمونهٔ اطلاعات قابل تحلیل را ببینید."
PERIODS = {"month": "ماه جاری", "quarter": "سه ماه اخیر", "year": "سال جاری"}
SAMPLE_DAY = "۱۴۰۵/۱۱/۱۹"
MAX_MONEY = 10**15
SEED_LINES = {
    "journal": [
        {"account": "502", "description": "هزینه اجاره دفتر بهمن‌ماه", "debit": "۲۸۰۰۰۰۰۰", "credit": ""},
        {"account": "201", "description": "بدهی به موجر", "debit": "", "credit": "۲۸۰۰۰۰۰۰"},
    ],
    "invoice": [
        {"title": "توسعه ماژول مدیریت کاربران", "description": "طراحی و تحویل ماژول", "qty": "۱", "unit": "خدمت",
         "price": "۵۰۰۰۰۰۰۰", "discount": "۰", "account": "402"},
        {"title": "پشتیبانی فنی ماهانه", "description": "نگهداری سامانه", "qty": "۱", "unit": "ماه",
         "price": "۲۵۰۰۰۰۰۰", "discount": "۰", "account": "403"},
    ],
}
DOC_FIELDS = {
    "journal": ("date", "doc_type", "reference", "description"),
    "invoice": ("customer", "date", "due", "number", "reference", "description",
                "tax_rate", "discount_total", "paid", "payment_method", "account", "payment_ref"),
}

# A capped preview per browser keeps sample interactions off the ledger.
_preview_sessions: OrderedDict = OrderedDict()
_preview_lock = Lock()


def sample_state():
    return {
        "expenses": deepcopy(DEMO["expenseSeed"]),
        "income": deepcopy(DEMO["incomeSeed"]),
        "banking": deepcopy(DEMO["bankSeed"]),
        "transactions": deepcopy(DEMO["initialTx"]),
        "invoices": deepcopy(DEMO["initialInvoices"]),
        "messages": [],
    }


def preview(request, change=None):
    key = request.cookies.get(CSRF_COOKIE)
    if not key:
        return sample_state()
    with _preview_lock:
        state = _preview_sessions.get(key)
        if state is None:
            state = sample_state()
        if change:
            change(state)
            _preview_sessions[key] = state
            _preview_sessions.move_to_end(key)
            if len(_preview_sessions) > 64:
                _preview_sessions.popitem(last=False)
        return deepcopy(state)


def form_value(form, name, limit=200):
    return str(form.get(name, "")).strip()[:limit]


def amount(value, *, fractional=False):
    normalized = search_text(value).replace(",", "").replace("٬", "").replace(" ", "").replace("٫", ".")
    if not normalized:
        return Decimal(0)
    whole, dot, part = normalized.partition(".")
    valid_fraction = fractional and part.isascii() and part.isdigit() and len(part) <= 6
    if not whole.isascii() or not whole.isdigit() or (dot and not valid_fraction) or len(whole) > 16:
        raise ValueError("مبلغ یا تعداد نامعتبر است.")
    result = Decimal(normalized)
    if result > MAX_MONEY:
        raise ValueError("مبلغ یا تعداد بیش از حد مجاز برای پیش‌نمایش است.")
    return result


def display(request, template, title, *, error=None, **context):
    return render(request, template, title, demo=True, error=error, status_code=422 if error else 200, **context)


def contains(query, *parts):
    return search_text(query) in search_text(" ".join(str(part) for part in parts))


def filtered_records(records, request):
    status = request.query_params.get("status", "")
    query = request.query_params.get("q", "")
    return [
        item for item in records
        if (not status or item.get("status") == status) and contains(query, *item.values())
    ]


def money(value):
    return format_fa(value) if isinstance(value, (int, Decimal)) else value


@router.get("/dashboard")
def dashboard(request: Request):
    kind = request.query_params.get("kind", "")
    period = period_from(request)
    chart = DEMO["chartData"][-int(period):]
    revenue, expense = sum(item["income"] for item in chart), sum(item["expense"] for item in chart)
    metrics = (
        ("درآمد", format_fa(revenue), "میلیون تومان", "arrow-down-left", "green"),
        ("هزینه", format_fa(expense), "میلیون تومان", "arrow-up-left", "peach"),
        ("سود خالص", format_fa(revenue - expense), "میلیون تومان", "wallet", "blue"),
        ("ماندهٔ نقدینگی", format_fa(342), "میلیون تومان", "credit-card", "violet"),
    )
    initial = [item for item in DEMO["transactions"] if not kind or item["type"] == kind]
    rows = [{
        **row, "status_tone": "green" if row["status"] == "تکمیل‌شده" else "peach",
        "detail": "/sales?id=" + row["id"] if row["id"].startswith("INV-") else None,
    } for row in filtered_records(initial, request)]
    return display(
        request, "dashboard.html", "داشبورد مالی", metrics=metrics, periods=DASHBOARD_PERIODS, chart_unit="میلیون تومان",
        chart=trend_geometry(chart), docs=status_panel({"posted": 164, "pending_approval": 45, "draft": 39}),
        rows=rows, period=period, kind=kind,
    )


@router.get("/accounting/new")
def journal_get(request: Request):
    return document(request, "journal")


@router.get("/sales/new")
def invoice_get(request: Request):
    return document(request, "invoice")


def document(request, kind, form=None):
    lines = deepcopy(SEED_LINES[kind])
    document_values = {
        "date": "۱۴۰۵/۱۱/۱۸", "due": "۱۴۰۵/۱۲/۱۸", "customer": DEMO["customers"][0]["name"],
        "doc_type": "سند عمومی", "number": "INV-1405-0249",
        "description": "" if kind == "journal" else "ارائه خدمات توسعه و پشتیبانی نرم‌افزار",
        "tax_rate": "۰", "discount_total": "۰", "paid": "۰",
        "payment_method": "واریز بانکی", "account": "بانک ملت",
    }
    error, notice, totals = None, None, {}
    action = form.get("action") if form is not None else "calculate"
    if form is not None and action != "sample":
        document_values = {name: form_value(form, name, 400) for name in DOC_FIELDS[kind]}
        line_keys = tuple(lines[0])
        columns = {key: form.getlist(f"line_{key}") for key in line_keys}
        lines = [
            dict(zip(line_keys, (str(value).strip()[:200] for value in row)))
            for row in zip(*columns.values())
        ][:25]
        minimum = 2 if kind == "journal" else 1
        blank = {key: "" for key in line_keys}
        if action == "reset":
            lines = [blank.copy() for _ in range(minimum)]
            document_values["description"] = ""
            document_values["reference"] = ""
        elif action == "add" and len(lines) < 25:
            lines.append(blank)
        elif isinstance(action, str) and action.startswith("remove:") and len(lines) > minimum:
            index = action.removeprefix("remove:")
            if index.isdigit() and int(index) < len(lines):
                lines.pop(int(index))
        while len(lines) < minimum:
            lines.append(blank.copy())

    try:
        if kind == "journal":
            debits = [amount(line["debit"]) for line in lines]
            credits = [amount(line["credit"]) for line in lines]
            totals = {"debit": sum(debits), "credit": sum(credits), "difference": sum(debits) - sum(credits)}
            account_codes = {item["code"] for item in DEMO["accounts"]}
            complete = (
                totals["debit"] > 0 and not totals["difference"] and document_values.get("description")
                and all(line["account"] in account_codes and bool(debit) != bool(credit)
                        for line, debit, credit in zip(lines, debits, credits))
            )
            if action == "submit" and not complete:
                raise ValueError("شرح و ردیف‌های معتبر و متوازن لازم است.")
        else:
            quantities = [amount(line["qty"], fractional=True) for line in lines]
            prices = [amount(line["price"]) for line in lines]
            gross = [qty * price for qty, price in zip(quantities, prices)]
            discount = sum(min(amount(line["discount"]), cost) for line, cost in zip(lines, gross))
            subtotal = sum(gross)
            discount += min(amount(document_values.get("discount_total", "")), subtotal - discount)
            tax = ((subtotal - discount) * amount(document_values.get("tax_rate", ""), fractional=True) / 100)
            tax = tax.quantize(Decimal(1), rounding=ROUND_HALF_UP)
            total = (subtotal - discount + tax).quantize(Decimal(1), rounding=ROUND_HALF_UP)
            paid = amount(document_values.get("paid", ""))
            totals = {"subtotal": subtotal, "discount": discount, "tax": tax, "total": total, "outstanding": max(0, total - paid)}
            valid_codes = {item["code"] for item in DEMO["incomeAccounts"]}
            valid_customers = {item["name"] for item in DEMO["customers"]}
            if action == "submit" and (
                document_values.get("customer") not in valid_customers or total <= 0 or paid > total
                or any(not line["title"] or qty <= 0 or line["account"] not in valid_codes
                       for line, qty in zip(lines, quantities))
            ):
                raise ValueError("مشتری، اقلام و مبالغ فاکتور را بررسی کنید.")
            if action == "payment" and not 0 < paid <= total:
                raise ValueError("مبلغ دریافت باید مثبت و حداکثر برابر مبلغ فاکتور باشد.")
        notices = {
            "submit": "اطلاعات برای ثبت در محیط نمایشی بررسی شد.",
            "draft": "پیش‌نویس در همین صفحه نمایش داده شد.",
            "payment": "پیش‌نمایش دریافت محاسبه شد.",
            "sample": "اطلاعات نمونه اعمال شد.",
        }
        notice = notices.get(action)
    except (ValueError, InvalidOperation) as problem:
        error = str(problem) if isinstance(problem, ValueError) else "مبلغ قابل محاسبه نیست."

    return display(
        request, "document.html", "ثبت سند حسابداری" if kind == "journal" else "صدور فاکتور فروش",
        kind=kind, lines=lines, values=document_values, totals=totals, notice=notice, error=error,
        accounts=DEMO["accounts"] if kind == "journal" else DEMO["incomeAccounts"], customers=DEMO["customers"],
        show_posting=action == "posting",
    )


@router.post("/accounting/new")
def journal_post(request: Request, form: Form):
    return document(request, "journal", form)


@router.post("/sales/new")
def invoice_post(request: Request, form: Form):
    return document(request, "invoice", form)


def update_ledger(state, form):
    kind = form_value(form, "kind")
    if kind not in ("receipt", "payment"):
        raise ValueError("نوع عملیات معتبر نیست.")
    party = form_value(form, "party")
    candidates = DEMO["partyCustomers"] if kind == "receipt" else DEMO["suppliers"]
    value = int(amount(form_value(form, "amount")))
    if party not in candidates or value <= 0:
        raise ValueError("طرف حساب و مبلغ معتبر را وارد کنید.")
    invoice_no = form_value(form, "invoice") if kind == "receipt" else ""
    if invoice_no:
        invoice = next((item for item in state["invoices"] if item["id"] == invoice_no), None)
        if not invoice or invoice["customer"] != party:
            raise ValueError("مشتری انتخاب‌شده با فاکتور مطابقت ندارد.")
        if value > invoice["total"] - invoice["paid"]:
            raise ValueError("مبلغ تخصیص‌یافته از مانده فاکتور بیشتر است.")
        invoice["paid"] += value
    prefix = "RCV" if kind == "receipt" else "PAY"
    count = sum(item["kind"] == kind for item in state["transactions"])
    state["transactions"].insert(0, {
        "id": f"{prefix}-1405-{count + 89:04d}", "kind": kind, "party": party,
        "amount": value, "invoice": invoice_no, "status": "ثبت‌شده",
        **{key: form_value(form, key) for key in ("date", "method", "account", "ref", "note")},
    })


@router.get("/receivables")
def receivables(request: Request, error=None):
    data = preview(request)
    tab = request.query_params.get("tab", "overview")
    customer = request.query_params.get("customer", DEMO["partyCustomers"][0])
    transactions = data["transactions"]
    invoices = data["invoices"]
    outstanding = sum(item["total"] - item["paid"] for item in invoices)
    rows = filtered_records(transactions, request)
    if tab in ("receipt", "payment"):
        rows = [item for item in rows if item["kind"] == tab]
    if tab == "ledger":
        rows = [item for item in rows if item["party"] == customer and item["kind"] == "receipt"]
        invoices = [item for item in invoices if item["customer"] == customer]
    snapshot = [
        ("دریافت‌ها", sum(item["amount"] for item in transactions if item["kind"] == "receipt" and item["status"] == "ثبت‌شده")),
        ("پرداخت‌ها", sum(item["amount"] for item in transactions if item["kind"] == "payment" and item["status"] == "ثبت‌شده")),
        ("ماندهٔ دریافتنی", outstanding),
    ]
    return display(
        request, "receivables.html", "دریافت، پرداخت و دفتر حساب", error=error,
        cards=[(label, format_fa(value), "تومان") for label, value in snapshot],
        rows=rows, invoices=invoices, tab=tab, customer=customer, today=SAMPLE_DAY,
        customers=DEMO["partyCustomers"], suppliers=DEMO["suppliers"],
        notice="عملیات نمایشی ثبت شد." if request.query_params.get("saved") == "1" else None,
    )


@router.post("/receivables")
def save_receivables(request: Request, form: Form):
    def change(state):
        if len(state["transactions"]) >= 24:
            raise ValueError("ظرفیت گردش‌های آزمایشی این نشست پر شده است.")
        update_ledger(state, form)

    try:
        preview(request, change)
    except ValueError as problem:
        return receivables(request, error=str(problem))
    return redirect(f"/receivables?{urlencode({'tab': form.get('kind'), 'saved': 1})}")


@router.get("/reports")
def reports(request: Request):
    report_names = {item["name"]: item for item in DEMO["reports"]}
    name = request.query_params.get("report", "صورت سود و زیان")
    period = request.query_params.get("period", "month")
    income, expense = 167_000_000, 54_500_000
    report_cards = {
        "صورت سود و زیان": [("درآمد عملیاتی", income), ("هزینه عملیاتی", expense), ("سود عملیاتی", income - expense)],
        "ترازنامه": [("دارایی‌ها", 395_000_000), ("بدهی‌ها", 118_000_000), ("حقوق مالکانه", 277_000_000)],
        "جریان وجوه نقد": [("ورودی وجه نقد", income), ("خروجی وجه نقد", expense)],
        "دفتر کل": [("تعداد اسناد نمونه", 128)],
        "دفتر معین اشخاص": [("حساب‌های نمونه", len(DEMO["partyCustomers"]) + len(DEMO["suppliers"]))],
        "گزارش مطالبات": [("ماندهٔ مطالبات", sum(item["total"] - item["paid"] for item in DEMO["initialInvoices"]))],
    }
    period = period if period in PERIODS else "month"
    name = name if name in report_names else "صورت سود و زیان"
    return display(
        request, "reports.html", "گزارش‌های مالی", reports=DEMO["reports"], periods=PERIODS.items(),
        selected=report_names.get(name, report_names["صورت سود و زیان"]), period=period,
        cards=[(label, format_fa(value), "" if label in ("تعداد اسناد نمونه", "حساب‌های نمونه") else "تومان")
               for label, value in report_cards.get(name, [])],
    )


@router.get("/assistant")
def assistant(request: Request):
    return display(
        request, "assistant.html", "دستیار هوشمند",
        messages=preview(request)["messages"], prompts=PROMPTS,
        draft=request.query_params.get("prompt", "")[:600],
    )


@router.post("/assistant")
def send_prompt(request: Request, form: Form):
    prompt = form_value(form, "prompt", 600)
    if not prompt:
        return assistant(request)

    def change(state):
        state["messages"] = [*state["messages"][-10:], ("user", prompt), ("assistant", ASSISTANT_REPLY)]

    preview(request, change)
    return redirect("/assistant")


@router.get("/settings")
def settings_page(request: Request):
    settings_tabs = (
        ("company", "شرکت", "نام و اطلاعات سازمانی از صفحهٔ کدینگ و شرکت فعال خوانده می‌شود."),
        ("roles", "کاربران و نقش‌ها", "مالک و مدیر می‌توانند کدینگ را تغییر دهند. حسابدار و مشاهده‌گر دسترسی خواندن دارند."),
        ("accounts", "کدینگ حساب‌ها", "ساختار کل، معین و تفصیلی و حساب‌های پیش‌فرض را در کدینگ مدیریت کنید."),
        ("tax", "اطلاعات مالیاتی", "اطلاعات نمونهٔ مالیاتی در محیط آزمایشی قابل مشاهده است."),
        ("notices", "اعلان‌ها", "اعلان نمونه‌ای برای نمایش وجود ندارد."),
    )
    selected = next((item for item in settings_tabs if item[0] == request.query_params.get("tab")), settings_tabs[0])
    return display(request, "settings.html", "تنظیمات", tabs=settings_tabs, selected=selected)


def workspace(request, section, error=None):
    if section not in PREVIEWS:
        raise HTTPException(404, "صفحه پیدا نشد.")
    config = DEMO["configs"][section]
    reports = preview(request)
    rows = reports.get(section, DEMO["sampleRows"][section])
    fields = ("date", "status")
    stats = [(item["label"], item["value"], item.get("unit")) for item in config["stats"]]
    if section in ("expenses", "income"):
        stats = [
            ("جمع مبلغ", format_fa(sum(item["amount"] for item in rows)), "تومان"),
            ("تعداد رکوردها", format_fa(len(rows)), "مورد"),
        ]
        rows = [{**item, "name": item["title"], "detail": item["party"], "amount": money(item["amount"])} for item in rows]
        fields = ("category", "account", "date", "status")
    elif section == "banking":
        fields = ("ref", "book", "difference", "date", "status")
        stats = [
            ("گردش بانک", format_fa(sum(item["bank"] for item in rows)), "تومان"),
            ("گردش دفاتر", format_fa(sum(item["book"] for item in rows)), "تومان"),
            ("مغایرت خالص", format_fa(sum(item["bank"] - item["book"] for item in rows)), "تومان"),
        ]
        rows = [{**item, "name": item["desc"], "amount": money(item["bank"]), "book": money(item["book"]),
                 "difference": money(item["bank"] - item["book"])} for item in rows]
    return display(
        request, "workspace.html", config["title"], subtitle=config["subtitle"], section=section,
        fields=fields, cards=stats, options=sorted({item["status"] for item in rows}),
        rows=filtered_records(rows, request), error=error, today=SAMPLE_DAY,
        detail=next((item for item in rows if item["id"] == request.query_params.get("id")), None),
        notice="اطلاعات نمونه به‌روزرسانی شد." if request.query_params.get("saved") == "1" else None,
    )


@router.get("/{section}")
def workspace_get(section: str, request: Request):
    return workspace(request, section)


@router.post("/{section}")
def workspace_post(section: str, request: Request, form: Form):
    if section not in PREVIEWS:
        raise HTTPException(404, "صفحه پیدا نشد.")

    def change(state):
        if section == "banking":
            item = next((row for row in state["banking"] if row["id"] == form.get("id")), None)
            if item is None:
                raise ValueError("گردش نمونه پیدا نشد.")
            if item["bank"] != item["book"]:
                raise ValueError("برای تطبیق باید مبلغ بانک و دفتر برابر باشد.")
            item["status"] = "تطبیق‌شده"
        else:
            title = form_value(form, "title")
            value = int(amount(form_value(form, "amount")))
            if not title or value <= 0:
                raise ValueError("شرح و مبلغ معتبر وارد کنید.")
            rows = state.setdefault(section, deepcopy(DEMO["sampleRows"][section]))
            if len(rows) >= 24:
                raise ValueError("ظرفیت رکوردهای آزمایشی این نشست پر شده است.")
            row = {
                "id": f"DEMO-{len(rows) + 1:04d}", "name": title, "title": title,
                "status": "پیش‌نویس" if section in ("purchases", "people") else "در انتظار",
                "date": form_value(form, "date") or SAMPLE_DAY, "amount": value if section in ("income", "expenses") else money(value),
                "detail": form_value(form, "party"),
                **{key: form_value(form, key) for key in ("party", "category", "account")},
            }
            rows.insert(0, row)

    try:
        preview(request, change)
    except ValueError as problem:
        return workspace(request, section, error=str(problem))
    return redirect(f"/{section}?saved=1")
