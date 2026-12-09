# نسخهٔ اصلاح‌شده با Ollama محلی

برای اجرای همین رابط پایتونی، راهنمای فارسی [اجرای ویندوز](docs/RUN_WINDOWS_FA.md) را ببینید.
گزارش تغییرات و محدودهٔ واقعی امکانات در [گزارش بررسی](docs/REVIEW_FIXES.md) آمده است.

# حساب‌یار AI | نسخهٔ تست دستی

این نسخه با Python و FastAPI اجرا می‌شود. در شرکت آزمایشی، کدینگ، اسناد، فاکتورها، دریافت و پرداخت، گردش‌های واردشدهٔ بانک و گزارش‌ها داده‌های مشترک PostgreSQL را می‌خوانند. داده‌های اولیهٔ شرکت آزمایشی ساختگی‌اند و در همان پایگاه آزمایشی ذخیره می‌شوند.

## راه‌اندازی ویندوز

از پوشه‌ای که `pyproject.toml` در آن است، دستورهای PowerShell را اجرا کنید. PostgreSQL با Docker یا نصب محلی قابل راه‌اندازی است.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose up -d db
alembic upgrade head
python -m uvicorn app.main:app --reload
```

برای ارتقای یک نصب موجود، تنظیمات `.env` و پایگاه داده‌اش را نگه دارید و `alembic upgrade head` را روی همان پایگاه اجرا کنید. از پایگاه جداگانه برای تست دستی و تست خودکار استفاده کنید.

### macOS و Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
cp .env.example .env
docker compose up -d db
alembic upgrade head
python -m uvicorn app.main:app --reload
```

[داشبورد](http://127.0.0.1:8000/dashboard)، [کدینگ حساب‌ها](http://127.0.0.1:8000/accounting/chart) و [API موجود](http://127.0.0.1:8000/docs) از یک سرور ارائه می‌شوند. ورود یک‌کلیکی شرکت ساختگی از روی `DEMO_MODE` در `.env` فعال می‌شود. مبلغ‌ها برای شرکت ریالی در فرم‌ها به تومان و در دفتر به ریال ذخیره می‌شوند. تاریخ فرم‌ها میلادی است.

## سناریوی تست دستی

1. در داشبورد روی **ورود به شرکت آزمایشی** بزنید. شرکت نمونه با کدینگ پایه، دورهٔ مالی باز، یک مشتری، یک تأمین‌کننده و چند سند قطعی آماده است.
2. در **فروش و فاکتورها** فاکتور جدید بسازید، یک ردیف خدمات اضافه کنید و **ذخیره پیش‌نویس** را بزنید. پس از بررسی مبلغ، **ثبت قطعی فاکتور** را بزنید و لینک **سند مرتبط** را باز کنید. خرید نیز با همین گردش‌کار از منوی خرید در دسترس است.
3. در **دریافت و پرداخت** همان فاکتور را انتخاب کنید و بخشی از مانده را دریافت کنید. ماندهٔ فاکتور و سند این دریافت را بررسی کنید.
4. در **بانک و صندوق**، CSV را به شکل زیر وارد کنید. تاریخ و مبلغ را از دریافت مرحلهٔ قبل بگیرید. برای پرداخت وجه، مبلغ منفی وارد کنید.

```csv
date,amount,reference
2026-12-07,500000,BANK-TEST-1
```

5. اگر همان حساب بانک، تاریخ و مبلغ در سند قطعی وجود داشته باشد، سند پیشنهادی را انتخاب و **تأیید تطبیق** کنید.
6. در **اسناد حسابداری** مقدار بدهکار و بستانکار یک پیش‌نویس دستی را متفاوت وارد کنید. ثبت قطعی باید رد شود. بعد از متوازن‌کردن ردیف‌ها، سند را قطعی کنید و در **تراز آزمایشی** نتیجه را ببینید.
7. هزینه یا درآمد ثبت کنید و **گزارش سود و زیان** را دوباره باز کنید. در **دستیار مالی** از «سود و زیان چقدر است؟» یا «مانده مطالبات چقدر است؟» استفاده کنید تا محاسبه و لینک گزارش منبع را ببینید.

## محدودهٔ تست

دستیار پاسخ‌های محاسباتی را از اسناد قطعی و مانده‌ها می‌گیرد. ورود گردش بانک با CSV انجام می‌شود. سرویس مدل ابری به‌صورت پیش‌فرض، OCR، وب‌سرویس بانک و ارسال صورتحساب به سامانه مؤدیان در این نسخه راه‌اندازی نشده‌اند. نرخ مالیات ورودی برای تست جریان محاسبه است.

## تست خودکار

پس از تنظیم `DATABASE_URL` و `TEST_DATABASE_URL` روی یک پایگاه آزمایشی جداگانه اجرا کنید:

```text
alembic upgrade head
python -m pytest -q
```


## دستیار هوشمند محلی (MVP)

این نسخه یک لایه Provider مستقل دارد و به‌صورت پیش‌فرض از Ollama روی همان سیستم استفاده می‌کند.
پس از نصب Ollama:

```powershell
ollama pull qwen2.5:3b
ollama serve
```

در ترمینال پروژه:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
python -m uvicorn app.main:app --reload
```

صفحه دستیار: `http://127.0.0.1:8000/assistant`

وضعیت موتور: `http://127.0.0.1:8000/api/v1/ai/health`

تنظیمات قابل تغییر در `.env`:
- `AI_PROVIDER=ollama` برای Ollama محلی
- `AI_BASE_URL=http://127.0.0.1:11434`
- `AI_MODEL=qwen2.5:3b`
- `AI_ENABLED=true`

برای سرویس‌های سازگار با OpenAI API (مانند برخی استقرارهای vLLM یا LM Studio)، می‌توان `AI_PROVIDER=openai-compatible`، آدرس `AI_BASE_URL`، مدل `AI_MODEL` و در صورت نیاز `AI_API_KEY` را تنظیم کرد. این حالت به‌صورت پیش‌فرض فعال نیست.

**محدوده MVP:** دستیار از محاسبات واقعی حسابداری برای زمینه پاسخ استفاده می‌کند و مدل محلی پاسخ را توضیح می‌دهد. اگر مدل در دسترس نباشد، پاسخ محاسباتی قبلی نمایش داده می‌شود. در این نسخه Agent هنوز عملیات نوشتنی اجرا نمی‌کند؛ RAG، OCR و مدل‌های ML/DL در این بسته پیاده‌سازی نشده‌اند و در فازهای بعدی اضافه می‌شوند. هیچ کلید API در رابط مرورگر ذخیره نمی‌شود.

## Frontend Design System (Phase 1)

The shared UI library is available under `components/ui` and can be previewed at `/design-system` after starting the Next.js app. The application now uses self-hosted Vazirmatn fonts, centralized design tokens, a responsive workspace shell, reusable form/table/card/modal primitives, semantic alerts and a toast notification provider.

See `docs/DESIGN_SYSTEM.md` for tokens, component APIs and usage examples. The design-system showcase uses sample values only; it is not a production financial screen.


## Authentication & Workspace (Phase 2)

The Next.js workspace now includes `/login`, `/register`, `/companies`, `/settings/team` and `/settings/security`. Authentication uses an HttpOnly cookie backed by revocable database sessions; company selection is stored on the current session. Company membership is validated server-side and roles are centralized in `app/core/permissions.py`.

Before running the updated application, apply the new migration:

```bash
alembic upgrade head
```

For the Next.js app, run FastAPI on port 8000 and Next.js on port 3000 during development. `FASTAPI_INTERNAL_URL` controls the Next.js API rewrite destination. In production, deploy behind HTTPS and set `ENVIRONMENT=production` and `AUTH_COOKIE_SECURE=true`. See `docs/PHASE2_AUTH_WORKSPACE.md` for endpoints, role boundaries and remaining production hardening.


## Phase 3 — Financial API Integration

The company-scoped financial API is available under `/api/v1/companies/{company_id}/finance`. It covers people, chart read access, journal drafts/posting, sales and purchase invoice lifecycle, invoice settlements, expenses/income, bank statement import and reconciliation. The consolidated Next.js entry point is `/finance`; the legacy financial page paths redirect to their matching module. See `docs/PHASE3_FINANCIAL_API.md` for the endpoint contract and known UI gaps.

Configure `FASTAPI_INTERNAL_URL` for the Next.js rewrite when the backend is not running at `http://127.0.0.1:8000`.

## Phase 3.1 — Complete Financial UI

See [`docs/PHASE3_1_FINANCIAL_UI.md`](docs/PHASE3_1_FINANCIAL_UI.md) for the delivered finance workspace, added endpoints, test status, manual end-to-end scenario, and production gates.


## Phase 4 — Reporting Center

The authenticated reporting API and live Next.js Reporting Center are documented in [`docs/PHASE4_REPORTING_CENTER.md`](docs/PHASE4_REPORTING_CENTER.md). Reports include dashboard, trial balance, general ledger, profit and loss, balance sheet, cash movement and party ledger. The reporting API excludes all journal entries except `posted` entries.

## Phase 5 — AI Workspace

Phase 5 adds company-scoped AI conversations, persistent message history, live provider health, posted-ledger company context, allowlisted read-only Agent tools, and hash-bound operation proposal review. See `docs/PHASE5_AI_WORKSPACE.md` for endpoints and safety boundaries.

Apply the new migration with `alembic upgrade head`. The proposal approval endpoint records owner/admin decisions against an immutable payload hash; it does not execute financial writes in this phase.
