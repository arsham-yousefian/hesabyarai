# Phase 7 — OCR & Document Intelligence

## قابلیت‌ها
- دریافت تصویر فاکتور و رسید در قالب JPEG، PNG و WEBP تا سقف ۸ مگابایت.
- اعتبارسنجی MIME و امضای فایل، هش SHA-256 و تشخیص آپلود تکراری در محدوده شرکت.
- اجرای OCR با Tesseract (در صورت نصب بودن) با زبان `fas+eng` و fallback به `eng`.
- استخراج اولیه تاریخ، شماره سند و نامزدهای مبلغ؛ خروجی صرفاً پیشنهادی و نیازمند بازبینی است.
- ثبت وضعیت پردازش و بازبینی انسانی.
- پس از تأیید انسانی و ارسال ردیف‌های حسابداری متوازن با شناسه حساب‌ها، پیش‌نویس سند واقعی از مسیر `finance.create_journal` ساخته می‌شود.
- سند به‌صورت قطعی ثبت نمی‌شود؛ Posting همچنان گردش مستقل حسابداری دارد.
- رویدادهای بارگذاری، رد و تأیید در Audit Log ثبت می‌شوند.
- جداسازی tenant در تمام جست‌وجوها و مسیرهای فایل رعایت شده است.

## نصب OCR
Tesseract باید روی سیستم میزبان نصب باشد و در PATH قرار گیرد. زبان فارسی (`fas`) و انگلیسی (`eng`) نیز باید نصب شده باشند. نبود Tesseract مانع بارگذاری تصویر نیست؛ سند با وضعیت `ocr_pending` ذخیره می‌شود و خطا به کاربر اعلام می‌شود.

## API
- `POST /api/v1/companies/{company_id}/documents/ocr` — multipart: `file`, optional `title`
- `GET /api/v1/companies/{company_id}/documents` — فهرست
- `GET /api/v1/companies/{company_id}/documents/{document_id}` — جزئیات
- `GET /api/v1/companies/{company_id}/documents/{document_id}/image` — تصویر با کنترل دسترسی
- `POST /api/v1/companies/{company_id}/documents/{document_id}/review` — `decision=reject` یا `decision=approve` همراه `entry_date`, `description`, `lines`

نمونه بدنه تأیید:
```json
{
  "decision": "approve",
  "entry_date": "2026-12-09",
  "description": "ثبت فاکتور خرید شماره ۱۲۳",
  "lines": [
    {"account_id": "UUID-حساب-هزینه", "debit": 1000000, "credit": 0},
    {"account_id": "UUID-حساب-پرداختنی", "debit": 0, "credit": 1000000}
  ]
}
```

## محدودیت‌ها
- OCR به‌تنهایی صحت مبلغ، واحد پول، تاریخ یا طرف حساب را تضمین نمی‌کند.
- استخراج فعلی مبتنی بر الگوهای متنی است؛ قالب‌های فاکتور ایرانی و دست‌نویس‌ها ممکن است به بازبینی بیشتری نیاز داشته باشند.
- فایل‌ها فعلاً در PostgreSQL به‌صورت BLOB ذخیره می‌شوند؛ برای مقیاس عملیاتی بهتر است Object Storage خصوصی و سیاست نگهداری/حذف تعریف شود.
- هیچ سندی بدون ارسال ردیف‌های متوازن و تأیید انسانی ساخته نمی‌شود.
