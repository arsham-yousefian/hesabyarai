# Phase 9 — Production & Commercialization (v0.9.0)

## هدف و وضعیت
این فاز زیرساخت عملیاتی انتشار را تقویت می‌کند؛ به معنی تأیید مستقل امنیت، ظرفیت یا آمادگی قانونی برای فروش عمومی نیست. پیش از عرضه واقعی باید آزمون‌های محیط staging و بازبینی امنیتی مستقل انجام شوند.

## تغییرات پیاده‌سازی‌شده

### امنیت و مشاهده‌پذیری
- افزودن `X-Frame-Options`, `Permissions-Policy` و HSTS در production؛ حفظ `nosniff`, CSP و `X-Request-ID` قبلی.
- ثبت ساختاریافته هر درخواست با شناسه، method، route template، status و مدت اجرا؛ مسیر/شناسه خام کاربر در label ثبت نمی‌شود.
- شمارنده‌های process-local برای درخواست، خطاهای 5xx و مجموع latency؛ endpoint سازگار با Prometheus در `/metrics` فقط با `METRICS_ENABLED=true` فعال می‌شود. به‌صورت پیش‌فرض خاموش است.
- readiness همچنان بررسی اتصال PostgreSQL و تطبیق Alembic head را انجام می‌دهد. `/health` صرفاً liveness است.
- محدودیت بدنه Caddy از 3MB به 10MB افزایش یافت تا با مسیر بارگذاری اسناد (حداکثر 8MB) سازگار باشد.
- محدودیت چرخش لاگ Docker برای جلوگیری از رشد نامحدود فایل لاگ.

### Backup & Restore
- `python -m app.maintenance backup --directory ./backups` پشتیبان custom-format با نام یکتا و permission محدود ایجاد می‌کند.
- فایل `.sha256` کنار dump تولید می‌شود.
- بازیابی فقط به دیتابیس جداگانه و خالی انجام می‌شود؛ نام دیتابیس مقصد باید با الگوی امن سازگار باشد و نمی‌تواند نام دیتابیس فعال باشد.
- نمونه اسکریپت‌های `Backup-Database.sh` و `Restore-Database.sh` اضافه شدند.
- restore را ابتدا در دیتابیس جداگانه اجرا و تعداد اسناد و توازن بدهکار/بستانکار را بررسی کنید؛ سپس برنامه را به دیتابیس بازیابی‌شده هدایت کنید.

## Runbook استقرار

1. محیط staging هم‌نسخه با production بسازید؛ PostgreSQL و نسخه پشتیبان را جداگانه نگه دارید.
2. مقادیر `.env.production.example` را در `.env.production` تنظیم کنید. از رمز دیتابیس حداقل 20 کاراکتر و `JWT_SECRET_KEY` تصادفی قوی حداقل 48 کاراکتر استفاده کنید.
3. اطمینان حاصل کنید `PUBLIC_ORIGIN` از HTTPS استفاده می‌کند، `AUTH_COOKIE_SECURE=true` و `DEMO_MODE=false` هستند.
4. قبل از ارتقا: `python -m app.maintenance backup --directory ./backups`.
5. اجرای preflight و migration: `python -m app.maintenance preflight` سپس `python -m alembic upgrade head`.
6. `docker compose -f deploy-compose.yml up -d --build`.
7. بررسی `/health`, `/ready`, ورود کاربر، انتخاب شرکت، گردش مالی، گزارش‌ها، OCR و endpointهای intelligence.
8. پس از هر انتشار، logهای `request_status` و `request_complete` را با `X-Request-ID` بررسی کنید.

## برنامه پشتیبان‌گیری پیشنهادی
- قبل از هر migration و در پایان هر روز کاری: backup.
- انتقال نسخه رمزگذاری‌شده به storage خارج از سرور و محدودشده؛ volume همان سرور به‌تنهایی backup محسوب نمی‌شود.
- retention نمونه: روزانه 14 نسخه، هفتگی 8 نسخه، ماهانه 12 نسخه؛ سیاست واقعی بر اساس RPO/RTO و الزامات مشتری تعیین شود.
- حداقل ماهی یک‌بار restore آزمایشی در دیتابیس مجزا و ثبت نتیجه.
- کلیدها و فایل `.env` را داخل dump یا مخزن Git قرار ندهید.

## آزمون امنیت و عملکرد — چک‌لیست اجباری پیش از فروش

- اجرای `python -m pytest -q` با PostgreSQL آزمایشی مجزا و migrations کامل.
- `npm ci && npm run lint && npm run build`.
- SAST/dependency audit برای Python و npm؛ اسکن image کانتینر و secret scanning.
- تست OWASP ASVS / Top 10: authentication، session revocation، CSRF، IDOR و tenant isolation، authorization، injection، upload validation، SSRF در AI provider، XSS، security headers و rate limiting.
- تست بار با سناریوهای واقعی: login، ثبت سند، دفتر کل، گزارش‌ها، OCR و intelligence؛ ثبت p50/p95/p99، throughput، CPU، RAM و DB connections.
- تست همزمانی و idempotency برای ثبت سند/پرداخت و تست بازیابی بعد از قطع DB.
- تعیین هدف‌های SLO، RPO و RTO با مالک محصول و مشتری؛ اعداد بدون اندازه‌گیری فرض نشوند.

## محدودیت‌های شناخته‌شده
- Metrics فعلی process-local است؛ با چند worker یا چند replica جمع تجمیعی نمی‌دهد و histogram/percentile ارائه نمی‌کند. برای production چندنمونه‌ای، Prometheus + Grafana یا سرویس مانیتورینگ بیرونی لازم است.
- Metrics endpoint با فعال‌سازی قابل دسترس می‌شود؛ آن را فقط در شبکه داخلی یا پشت کنترل دسترسی reverse proxy قرار دهید.
- Backup در این فاز همچنان نیازمند `pg_dump` روی PATH یا مسیر Docker محلی موجود است. برای دیتابیس managed باید سیاست snapshot/provider اجرا شود.
- رمزنگاری backup در خود برنامه انجام نمی‌شود؛ رمزنگاری در مقصد ذخیره‌سازی/انتقال الزامی است.
- تست نفوذ مستقل، load test واقعی، failover، DR خارج از منطقه و بررسی حقوقی/مالیاتی/حریم خصوصی انجام نشده‌اند.
- هشداردهی فعال (PagerDuty/Email/SMS)، APM توزیع‌شده و داشبورد Grafana provision نشده‌اند.
- `deploy-compose.yml` نمونه استقرار تک‌سروری است، نه معماری HA.

## تعریف Done تجاری
- آزمون‌های خودکار و build در CI سبز.
- تست restore موفق و مستند با RPO/RTO مصوب.
- تست بار با معیارهای توافق‌شده و ظرفیت رزروشده.
- بازبینی مستقل امنیت و رفع یافته‌های بحرانی/بالا.
- قرارداد پردازش داده، سیاست نگهداری/حذف، شرایط خدمات، پشتیبانی و فرایند incident response آماده.
- onboarding، آموزش حسابدار، مهاجرت داده و پشتیبانی مشتری تعریف شده.
