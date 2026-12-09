# استقرار و بازیابی حساب‌یار

این دستورها برای یک میزبان Linux با Docker Compose، دامنه و دسترسی HTTPS نوشته شده‌اند. برای ویندوز محلی، Start-Local.cmd یا Start-Presentation.cmd را اجرا کنید.

## راه‌اندازی HTTPS

۱. DNS دامنه را به میزبان وصل کنید و پورت‌های ۸۰ و ۴۴۳ را برای Caddy باز کنید. پایگاه داده و برنامه در شبکهٔ داخلی Compose هستند.

۲. از .env.production.example یک کپی به نام .env.production بسازید. PUBLIC_ORIGIN را به شکل https://your-domain.example بدون اسلش پایانی وارد کنید. برای JWT_SECRET_KEY و POSTGRES_PASSWORD دو مقدار مستقل تولید کنید. نمونهٔ تولید یک مقدار مناسب در پایتون:

```bash
python -c 'import secrets; print(secrets.token_urlsafe(48))'
```

رمز PostgreSQL در DATABASE_URL و POSTGRES_PASSWORD باید یکسان باشد. AUTH_COOKIE_SECURE=true و DEMO_MODE=false را نگه دارید. برای بازیابی ایمیلی، SMTP_HOST، SMTP_PORT، SMTP_FROM و در صورت نیاز کاربر و رمز SMTP را تنظیم کنید. مقدار پیش‌فرض پورت ۵۸۷ با STARTTLS است. برای TLS از ابتدای اتصال، SMTP_IMPLICIT_TLS=true را با پورت سرویس‌دهنده تنظیم کنید. SUPPORT_EMAIL نشانی تماس شماست. اگر Ollama در شبکهٔ خصوصی سرور اجرا می‌شود، AI_BASE_URL را به نشانی قابل دسترس از کانتینر تنظیم و AI_ENABLED=true کنید.

۳. اجرای اولیه یا ارتقا. در ارتقا، ورود نوشتن را به‌طور موقت متوقف کنید و نسخهٔ پشتیبان را در محلی خارج از بنای سرویس ذخیره کنید. نمونهٔ پشتیبان‌گیری در بخش بعد آمده است.

```bash
docker compose --env-file .env.production -f deploy-compose.yml build app
docker compose --env-file .env.production -f deploy-compose.yml up -d --wait db
docker compose --env-file .env.production -f deploy-compose.yml run --rm app alembic upgrade head
docker compose --env-file .env.production -f deploy-compose.yml up -d
```

۴. قبل از دعوت کاربران، /ready را از دامنه بررسی کنید. یک کاربر آزمایشی بسازید، پیوند بازیابی را به صندوق خودش بفرستید و ورود با رمز جدید را بررسی کنید. لاگ عملیاتی خطا و زمان اجرا را با کد پیگیری نمایش می‌دهد. دستور پشتیبانی:

```bash
docker compose --env-file .env.production -f deploy-compose.yml logs --since 30m app
```

## پشتیبان

پشتیبان PostgreSQL را در پوشه‌ای محدود و خارج از Volume داده نگه دارید. پیش از ارتقا پشتیبان بگیرید. این دستور را با زمان‌بند میزبان به تناوب دلخواه اجرا کنید و یک نسخه را بیرون از میزبان نگه دارید. نمونهٔ اجرای باینری روی Linux:

```bash
mkdir -p backups
chmod 700 backups
umask 077
backup_file="backups/hesabyar-$(date -u +%Y%m%dT%H%M%SZ).dump"
if docker compose --env-file .env.production -f deploy-compose.yml exec -T db pg_dump -U hesabyar -d hesabyar -Fc > "${backup_file}.partial"; then
  mv "${backup_file}.partial" "$backup_file"
fi
```

در نصب محلی، Backup-Database.cmd از اتصال فعلی پشتیبان می‌گیرد. برای پاکسازی دوره‌ای توکن‌ها و شمارنده‌های منقضی، در کانتینر برنامه python -m app.maintenance purge-expired-auth را اجرا کنید.

## تمرین بازیابی

در محیط آزمایشی و با حساب مجاز PostgreSQL، پایگاه خالی جداگانه بسازید. ابزار بازیابی از جایگزین‌کردن پایگاه فعال یا پایگاه دارای داده جلوگیری می‌کند. فقط از آرشیو پشتیبان مورد اعتماد استفاده کنید.

```bash
docker compose --env-file .env.production -f deploy-compose.yml exec -T db createdb -U hesabyar -T template0 hesabyar_review
docker compose --env-file .env.production -f deploy-compose.yml run --rm -T app python -m app.maintenance restore --archive - --target-database hesabyar_review < backups/NAME.dump
```

خروجی بازیابی شامل نسخهٔ طرح، شمار اسناد و جمع بدهکار و بستانکار قطعی است. آن را با دادهٔ زمان پشتیبان تطبیق دهید و ورود کاربر و نمونه گزارش را روی محیط جدا بررسی کنید. تنظیمات استقرار و کلیدها را مستقل و امن نگه دارید. برای جابه‌جایی سرویس به پایگاه بازیابی‌شده، پس از این کنترل‌ها DATABASE_URL سرویس را در یک پنجرهٔ نگه‌داری تغییر دهید.

در آزمایش این انتشار PostgreSQL 16 برای ارتقا، پشتیبان و بازیابی استفاده شد. اعتبار تنظیم Caddy بررسی شد. اجرای Compose، تحویل SMTP و DNS/TLS باید در میزبان مقصد اعتبارسنجی شوند.
