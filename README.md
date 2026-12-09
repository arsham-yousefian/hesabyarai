# حساب‌یار AI — نسخهٔ ۰٫۱۰٫۳

[راهنمای مرحله‌های ۳ و ۴](docs/PHASE34_RELEASE_FA.md) · [Phase 5.1](docs/PHASE5.1_AGENT_EXECUTION_SECURITY.md) · [Phase 6](docs/PHASE6_RAG_FINANCIAL_INTELLIGENCE_FA.md) · [استقرار، پشتیبان و بازیابی](docs/DEPLOYMENT_FA.md)

هویت بصری رسمی سرمه‌ای و زمردی، نشان TechnoTek و نمایش فارسی راست‌به‌چپ روی رابط پایتون و Next.js اعمال شده است. اصلاحیه‌های ورود دمو و پردازش مبالغ دستیار نیز در این بسته قرار دارند. [جزئیات طراحی و بررسی‌ها](docs/BRAND_NAVY_EMERALD_FA.md).

مرحلهٔ ۱ (اصلاح ایرادهای تأییدشده) و مرحلهٔ ۲ (هستهٔ حسابداری) از برنامهٔ بازبینی محصول، همراه با ظاهر تازه برای ارائه.

سامانه با Python / FastAPI و PostgreSQL اجرا می‌شود. Ollama همچنان موتور پیش‌فرض هوش مصنوعی است. فروش، خرید، دریافت و پرداخت، بانک، گزارش‌ها و گفتگوهای قبلی حفظ شده‌اند.

## اجرای ساده در ویندوز

1. ZIP را در یک پوشهٔ جدید استخراج کنید. اگر نسخهٔ قبلی دارید، فایل `.env` آن را در پوشهٔ جدید کپی کنید؛ `.venv` را کپی نکنید.
2. سرور قبلی را با `Ctrl+C` متوقف کنید. Docker Desktop و Ollama را باز نگه دارید.
3. برای کار معمولی، `Start-Local.cmd` را اجرا کنید. برای ارائه و دمو، `Start-Presentation.cmd` را اجرا کنید.
4. پس از پیام `Application startup complete`، [صفحهٔ ورود](http://127.0.0.1:8000/login) را باز کنید. پنجرهٔ اجرا باید باز بماند.

در حالت ارائه، دکمهٔ «ورود به دموی تعاملی» یک شرکت مستقل با داده‌های ساختگی می‌سازد. دمو از همان محاسبات واقعی دفتر استفاده می‌کند و با برچسب مشخص نمایش داده می‌شود.

پیش از ارتقای یک دیتابیس قدیمی، اجراکننده پشتیبان باینری می‌گیرد. شکست پشتیبان‌گیری، مهاجرت را متوقف می‌کند. دیتابیس خارجی به ابزار `pg_dump` سازگار روی PATH نیاز دارد. فایل‌های پشتیبان در پوشهٔ `backups` قرار می‌گیرند؛ این پوشه را جدا از پروژه نگه‌داری کنید.

[راهنمای اجرای ویندوز و ارتقا](docs/RUN_WINDOWS_FA.md) · [راهنمای کامل مرحله‌های ۱ و ۲](docs/PHASE12_LEDGER_030_FA.md) · [گزارش اعتبارسنجی](docs/VALIDATION_030_FA.md)

## Phase 6 — RAG و هوشمندی مالی

- پایگاه دانش اسناد شرکت با chunking، hash deduplication و جست‌وجوی مستند و ارجاع‌پذیر.
- تحلیل ماهانه درآمد، هزینه و سود خالص بر اساس اسناد قطعی.
- هشدار جهش غیرعادی هزینه با قاعده median/MAD و فهرست گردش‌های بانکی تطبیق‌نشده.
- جداسازی کامل داده‌های اسناد و قطعات بر اساس شرکت.
- جزئیات API و محدودیت‌ها در `docs/PHASE6_RAG_FINANCIAL_INTELLIGENCE_FA.md`.

## امکانات این نسخه

- فرم‌های متصل به شرکت زمان بازشدن؛ توقف ثبت فرم قدیمی بعد از تغییر شرکت در تب دیگر.
- واحد یکسان پول در رابط پایتون و API: برای شرکت IRR تمام مبالغ به **ریال** هستند. اعداد ذخیره‌شدهٔ قبلی تبدیل نشده‌اند؛ برچسب و ورود رابط قبلی اصلاح شده است.
- حساب کل، معین و تفصیلی؛ حساب‌های پیش‌فرض؛ اشخاص مستقل از کدینگ؛ پروژه، مرکز هزینه و قرارداد روی ردیف سند.
- کارتابل سند: پیش‌نویس، ارسال، تأیید یا برگشت، اصلاح و ثبت قطعی؛ کنترل نسخه هنگام تغییر سند.
- ثبت قطعی توسط مالک یا مدیر؛ حسابدار پیش‌نویس می‌سازد و ارسال می‌کند. مدیر نمی‌تواند سند دستی ایجادشده یا آخرین‌بار ویرایش‌شده به دست خودش را تأیید کند. ثبت مستقیم مالک با رویداد جداگانه قابل پیگیری است.
- اصلاح سند دستی قطعی با سند معکوس؛ اصل سند و ردیف‌های آن تغییر نمی‌کنند. برگشت عمومی برای سند عملیاتی فاکتور و تسویه مجاز نیست، زیرا باید ارتباط زیرسیستم هم اصلاح شود.
- افتتاحیهٔ اولیه، قفل تاریخ، بستن حساب‌های موقت، بازگشایی با سند معکوس اختتامیه و انتقال ماندهٔ سال بعد.
- دفتر پیوسته: انتقال سال یک تصویر افتتاحیهٔ کنترل‌شده می‌سازد؛ مانده‌ها دوباره در دفتر ثبت نمی‌شوند.
- دفتر تفصیلی با فیلتر شخص، پروژه، قرارداد، مرکز هزینه و حساب؛ ماندهٔ ابتدای بازه و خروجی CSV.
- ردپای تغییرات با کاربر، زمان، قبل و بعد؛ حفاظت پایگاه داده از تغییر اسناد قطعی و تاریخچه.
- ماندهٔ تاریخی فاکتورها، جمع همه حساب‌های نقد و بانک طبقه‌بندی‌شده، حذف انتقال داخلی از گردش خالص نقد در سطح سند.
- محافظت درخواست‌های مالی در برابر تکرار و بررسی واقعی اعتبار نشست در مسیر Next.js.

## مسیرهای اصلی

| بخش | مسیر |
| --- | --- |
| ورود و ثبت‌نام | `/login` و `/register` |
| داشبورد واقعی | `/dashboard` |
| کدینگ و انتخاب شرکت | `/accounting/chart` |
| اسناد و فرم ثبت | `/accounting` و `/accounting/new` |
| کارتابل، دوره‌ها، ابعاد، دفتر تفصیلی و تاریخچه | `/ledger-control` |
| اشخاص | `/people` |
| گزارش‌ها | `/reports` |
| دستیار مالی | `/assistant` |
| وضعیت Ollama | `/api/v1/ai/health` |
| مستندات API | `/docs` |

## Ollama

نصب قبلی `qwen2.5:3b` کافی است؛ نیاز به دانلود دوباره نیست. در `.env`:

```ini
AI_ENABLED=true
AI_PROVIDER=ollama
AI_BASE_URL=http://127.0.0.1:11434
AI_MODEL=qwen2.5:3b
```

Ollama باید اجرا باشد. نصب تازهٔ مدل فقط در صورت نبودن آن با `ollama pull qwen2.5:3b` انجام می‌شود. استفادهٔ محلی به کلید API یا اشتراک ابری نیاز ندارد. در نبود مدل، پاسخ محاسباتی با برچسب جداگانه ارائه می‌شود. دستیار اجازهٔ تغییر مستقیم دفتر ندارد؛ تأیید پیشنهاد AI به‌تنهایی سند مالی ایجاد نمی‌کند.

## توسعه و آزمون

برای Linux/macOS یک محیط Python بسازید، `python -m pip install -e '.[dev]'` را اجرا کنید، تنظیمات را از `.env.example` بردارید و PostgreSQL را راه‌اندازی کنید. برای ارتقای دیتابیس موجود ابتدا پشتیبان بگیرید:

```bash
python -m app.maintenance preflight
python -m alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

آزمون‌ها فقط روی دیتابیس موقت اجرا شوند؛ `DATABASE_URL` و `TEST_DATABASE_URL` باید به همان دیتابیس موقت اشاره کنند:

```bash
python -m alembic upgrade head
python -m pytest -q
```

رابط Next.js موجود با `Start-Next.ps1` روی پورت ۳۰۰۰ اجرا می‌شود و به پایتون پورت ۸۰۰۰ متصل است. مسیرهای اصلی مالی به همان رابط عملیاتی پایتون هدایت می‌شوند؛ مرکز عملیات `/finance`، انتخاب شرکت و صفحه‌های مدیریت نشست و اعضای Next.js نیز حفظ شده‌اند. ساخت آن با `npm ci`، `npm run lint` و `npm run build` انجام می‌شود.

## محدوده

این انتشار برای تست و ارائهٔ مرحله‌های ۱ و ۲ آماده شده است. عرضهٔ عمومی، ارزیابی حسابدار مستقل و مراحل بعدی برنامه کار جداگانه‌اند. صورت جریان نقد کامل به تفکیک فعالیت، سامانهٔ مؤدیان، حقوق و دستمزد، تولید، انبار صنعتی، OCR و آموزش ML/DL در این انتشار اضافه نشده‌اند. تاریخ فرم‌ها میلادی است. تاریخچهٔ حسابرسی جدید از زمان ارتقا ثبت می‌شود؛ سابقهٔ پیش از آن بازسازی نشده است.

شمارهٔ «Phase» در اسناد قدیمی پوشهٔ docs به انتشارهای پیشین مربوط است. برنامهٔ جاری در `PHASE12_LEDGER_030_FA.md` توضیح داده شده است.


## Phase 5.1 — Agent Execution & Security

- پیشنهاد AI از نوع `journal_draft` پس از تأیید مالک/مدیر، دوباره از نظر هش، حساب‌های فعال، طرف‌حساب و دوره مالی اعتبارسنجی می‌شود.
- اجرای تأییدشده از سرویس واقعی حسابداری (`finance.create_journal`) استفاده می‌کند و فقط سند `draft` با منبع `ai_agent` می‌سازد؛ AI امکان ثبت قطعی سند را ندارد.
- شناسهٔ عملیات پایدار، قفل ردیف شرکت و شناسهٔ یکتای سند از ایجاد سند تکراری در retry جلوگیری می‌کند. تأیید مجدد همان پیشنهاد، نتیجهٔ قبلی را برمی‌گرداند.
- رویدادهای `ai_proposal_executed` و `ai_proposal_rejected` در `ledger_audit_events` ثبت می‌شوند.
- تمام مسیرها همچنان با عضویت شرکت و `company_id` محدودند؛ فقط مالک/مدیر مجاز به تأیید و اجرای پیشنهاد است.
- مهاجرت جدید: `0009_ai_agent_execution` (پس از `0008_release_workflows`).

این فاز فقط اجرای امن پیش‌نویس سند روزنامه را پیاده‌سازی می‌کند؛ فاکتور، پرداخت، بانک و اجرای SQL آزاد در محدودهٔ ابزارهای نوشتنی نیستند.


## Phase 7 — OCR & Document Intelligence
See `docs/PHASE7_OCR_DOCUMENT_INTELLIGENCE_FA.md`. Image intake, OCR extraction, company-scoped review, audit logging, and human-approved journal draft creation are available. Install Tesseract with Persian and English language packs for OCR.


## Phase 8 — Advanced Financial Intelligence
The company-scoped intelligence API now includes:
- `GET /api/v1/companies/{company_id}/intelligence/cash-forecast`
- `GET /api/v1/companies/{company_id}/intelligence/receivables-payables`
- `GET /api/v1/companies/{company_id}/intelligence/performance`
- `GET /api/v1/companies/{company_id}/intelligence/alerts`

All analytics are read-only and use posted journal entries and posted invoices/payments. Cash projections are scenario estimates based on open posted invoice due dates and configurable collection/payment assumptions. See `docs/PHASE8_ADVANCED_FINANCIAL_INTELLIGENCE_FA.md`.


## Phase 9 — Production & Commercialization (v0.9.0)

Operational hardening, request correlation/security headers, optional Prometheus process metrics, backup checksums, and a separate-database restore workflow are documented in `docs/PHASE9_PRODUCTION_COMMERCIALIZATION_FA.md`. Before commercial launch, complete the documented staging security review, load tests, restore drill, and legal/privacy readiness checks.


## Phase 10.2 — Banking Hub
See `docs/PHASE10_2_BANKING_HUB_FA.md`. Apply migrations with `alembic upgrade head`.


[Phase 10.3 — گزارش جامع نقدینگی و هوشمندی بانکی](docs/PHASE10_3_BANK_AWARE_LIQUIDITY_FA.md)
