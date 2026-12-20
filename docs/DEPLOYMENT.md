# استقرار و عملیات

## مرز تولید

`compose.prod.yaml` پایه استقرار است، نه تأیید آمادگی تولید. پیش از انتشار، TLS را در پراکسی مورد اعتماد خاتمه دهید و دسترسی مستقیم به origin را محدود کنید. تنظیم هدر HTTPS فقط باید از پراکسی مورد اعتماد ممکن باشد. تنظیمات توسعه، OTP کنسولی و پرداخت fake را در تولید استفاده نکنید.

از `.env.production.example` یک `.env.production` خصوصی بسازید. کلید Django تصادفی و حداقل ۵۰ کاراکتری، رمز قوی PostgreSQL، میزبان‌های مجاز صریح، originهای HTTPS، bucket و region واقعی S3-compatible را تنظیم کنید. کلیدهای S3 را جفت تنظیم کنید یا از نقش میزبان استفاده کنید. این فایل را commit نکنید. تنظیمات تولید در برابر برخی مقادیر پیش‌فرض ناامن خطا می‌دهند.

```powershell
docker compose --env-file .env.production -f compose.prod.yaml config
docker compose --env-file .env.production -f compose.prod.yaml build
docker compose --env-file .env.production -f compose.prod.yaml up -d
docker compose --env-file .env.production -f compose.prod.yaml ps
docker compose --env-file .env.production -f compose.prod.yaml exec backend python manage.py check
docker compose --env-file .env.production -f compose.prod.yaml exec backend python manage.py migrate
```

خروجی `config` ممکن است مقادیر حساس را نمایش دهد؛ آن را منتشر نکنید. پیش از migration از دیتابیس بکاپ بگیرید. Swagger فقط در DEBUG ثبت می‌شود. رسانه تولید در S3 ذخیره می‌شود.

## پیامک و پرداخت

ارائه‌دهنده پیامک و پرداخت واقعی پیکربندی نشده است. `SMS_ADAPTER=disabled` و `PAYMENT_ADAPTER=disabled` را تا پیاده‌سازی و آزمون اتصال واقعی حفظ کنید. در این وضعیت جریان‌های وابسته قابل استفاده واقعی نیستند. بازگشت مرورگر به معنی پرداخت موفق نیست؛ تأیید سمت سرور لازم است.

## بکاپ و بازیابی

روی میزبان عملیات با Docker Compose و ابزار `age`، کلید عمومی recipient و مقصد امن خارج از میزبان را آماده کنید. کلید خصوصی را جدا نگه دارید. از ریشه پروژه در shell سازگار با Bash:

```bash
export BACKUP_AGE_RECIPIENT='age1...'
export BACKUP_DIR=/secure/off-host-mount/coffee-store
./scripts/backup-postgres.sh
```

اسکریپت به‌طور پیش‌فرض از Compose تولید و `.env.production` استفاده می‌کند؛ `COMPOSE_FILE` و `ENV_FILE` قابل تنظیم‌اند. بکاپ با `pg_dump` و age رمز می‌شود. زمان‌بندی روزانه، انتقال خارج از میزبان و هشدار شکست را جداگانه تنظیم کنید. نگهداری محلی فایل‌های رمز‌شده ۳۰ روز است.

**بازیابی مخرب است.** فقط در محیط بازیابی جداگانه با دیتابیس هدف بررسی‌شده:

```bash
export BACKUP_FILE=/secure/off-host-mount/coffee-store/backup.dump.age
export RESTORE_CONFIRM=YES
./scripts/restore-postgres.sh
```

هویت خصوصی age باید برای رمزگشایی در دسترس امن باشد. پس از بازیابی، سلامت Django و روابط سفارش، پرداخت و موجودی را بررسی کنید. تمرین ماهانه بازیابی، ثبت زمان و پایش لازم است. اهداف RPO=24h و RTO=8h بدون تمرین واقعی تأیید نشده‌اند.

## نگهداری

لاگ JSON به stdout می‌رود. چرخش حجمی Docker به‌تنهایی نگهداری ۳۰روزه را تضمین نمی‌کند؛ خروجی را به سامانه لاگ با سیاست نگهداری و هشدار منتقل کنید. سوابق حسابرسی تجاری حداقل یک سال نگهداری شوند. دسترسی، مانیتورینگ، TLS، ذخیره‌سازی رسانه و بازیابی باید در محیط واقعی آزمایش شوند.
