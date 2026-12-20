# راهنمای نصب و به‌روزرسانی فروشگاه قهوه

این نسخه از آرشیو اصلاح‌شده قبلی توسعه یافته است. اجرای کامل Docker، PostgreSQL و آزمون‌های یکپارچه در محیط تحویل ممکن نبود؛ پیش از استفاده عملی مراحل زیر را در محیط توسعه اجرا کنید. این بسته شامل پایگاه داده، فایل `.env`، بکاپ SQL یا اطلاعات Git نیست.

## پشتیبان‌گیری و اعمال

در PowerShell و در پوشه پروژه فعلی، ابتدا از فایل‌ها و دیتابیس نسخه پشتیبان بگیرید. مثال (نام سرویس و متغیرهای دیتابیس مطابق compose.yaml):

```powershell
docker compose exec db pg_dump -U coffee -d coffee_store -Fc -f /tmp/coffee-backup.dump
docker compose cp db:/tmp/coffee-backup.dump .\coffee-backup.dump
```

اگر نام کاربر یا دیتابیس در `.env` متفاوت است، همان مقادیر را جایگزین کنید. از فایل‌های پروژه، `.env` و رسانه‌های موجود نیز جداگانه نسخه پشتیبان بگیرید. ZIP را در پوشه‌ای جدا استخراج کنید؛ پس از مقایسه، فایل‌های پروژه را روی نسخه محلی اعمال کنید. `.env`، داده‌های رسانه و تنظیمات اختصاصی خود را حفظ کنید. برای پروژه Git بهتر است روی یک شاخه جدا کار کنید.

## راه‌اندازی توسعه

اگر `.env` ندارید، از `.env.example` کپی بگیرید و کلید تصادفی و تنظیمات محلی را تنظیم کنید. فایل `.env` را وارد Git نکنید. تنظیمات توسعه برای تولید مناسب نیستند.

```powershell
Copy-Item .env.example .env # فقط اگر .env موجود نیست
docker compose config
docker compose up -d --build
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py createsuperuser
```

فرمان ساخت مدیر، ایمیل و رمز را تعاملی دریافت می‌کند. مدیر کل از طریق پنل مدیریت می‌تواند حساب مدیر فروشگاه بسازد. هیچ حساب پیش‌فرضی ایجاد نمی‌شود. برای ایجاد دسته‌های اولیه، در صورت نیاز:

```powershell
docker compose exec backend python manage.py seed_coffee_categories
```

این فرمان فقط دسته‌های مفقود را می‌سازد و اطلاعات موجود را تغییر نمی‌دهد. محصولات نمونه به‌صورت خودکار ساخته نمی‌شوند. از پنل مدیریت دسته، محصول و تنوع بسازید و موجودی تنوع را در بخش موجودی ویرایش کنید؛ رکورد موجودی صفر هنگام ساخت تنوع ایجاد می‌شود. هزینه ارسال را در تنظیمات مدیریت وارد کنید.

- فروشگاه: http://localhost:5173
- ورود مدیریت: http://localhost:5173/manage/login
- پنل فنی: http://localhost:8000/admin/
- مستندات API در توسعه: http://localhost:8000/api/docs/

ورود مشتری با موبایل و رمز و ورود مدیر با ایمیل و رمز است. حساب مشتری پس از ثبت‌نام نیاز به تأیید OTP دارد. در محیط توسعه تنظیمات SMS_ADAPTER=console برای مشاهده کد توسعه است؛ در تولید سرویس واقعی باید پیکربندی شود. پرداخت آزمایشی فقط برای توسعه است؛ در تولید بدون درگاه پیکربندی‌شده پرداخت موفق شبیه‌سازی نمی‌شود.

## بررسی محلی

```powershell
docker compose ps
docker compose logs --tail=100 backend
docker compose exec backend python manage.py check
docker compose exec backend python manage.py makemigrations --check --dry-run
docker compose exec backend python manage.py test
docker compose exec frontend npm run typecheck
docker compose exec frontend npm test
docker compose exec frontend npm run build
```

در مرورگر با یک مشتری تأییدشده وارد شوید، خارج شوید و با همان مشخصات دوباره وارد شوید. در صورت خطا، متن پیام و لاگ backend را بررسی کنید؛ محدودیت تعداد درخواست‌ها ممکن است ورود را موقتاً مسدود کند. دسترسی مشتری به `/manage` و API مدیریت باید رد شود. مدیر کل می‌تواند مدیر ایجاد کند؛ مدیر عادی به مدیریت حساب مدیران دسترسی ندارد. سفارش‌ها فقط طبق قواعد وضعیت و پرداخت قابل تغییر هستند.

از `docker compose down -v` استفاده نکنید؛ این دستور می‌تواند داده‌ها را حذف کند. برای محیط تولید از `compose.prod.yaml` و `.env.production.example` به‌عنوان الگو استفاده کنید؛ HTTPS، کلیدها، ذخیره‌سازی رسانه، سرویس پیامک و پرداخت واقعی و سیاست پشتیبان‌گیری را پیش از استقرار بررسی کنید. اجرای تولید در این تحویل تأیید نشده است.
