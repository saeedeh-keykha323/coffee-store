# راه‌اندازی توسعه

## Docker (مسیر پیشنهادی)

پیش‌نیاز: Docker Desktop با Compose v2. در ریشه پروژه، در صورت نبود `.env` آن را از `.env.example` بسازید. کلید Django را با مقدار تصادفی جایگزین کنید؛ فایل محیطی را commit نکنید. نمونه‌ها فقط برای توسعه محلی‌اند.

```powershell
Copy-Item .env.example .env # فقط در صورت نبود فایل
notepad .env
docker compose config
docker compose up -d --build
docker compose ps
docker compose logs --tail 100 backend
```

سرویس‌ها: `db`، `redis`، `backend`، `celery_worker`، `celery_beat` و `frontend`. entrypoint توسعه migrationها را اعمال می‌کند. پس از سلامت backend:

```powershell
docker compose exec backend python manage.py createsuperuser
docker compose exec backend python manage.py seed_coffee_categories
```

مدیر کل با ایمیل و رمز ساخته می‌شود. دستور دسته‌بندی فقط برای داده اولیه است. هزینه ارسال را طبق [راهنمای مدیریت](ADMIN_GUIDE.md) تنظیم کنید. برای داده نمایشی کامل، فقط روی دیتابیس دورریختنی توسعه:

```powershell
docker compose exec backend python manage.py seed_demo --confirm-demo
```

این فرمان نیازمند DEBUG است و مشتری، محصول، تصویر، موجودی و سفارش نمونه می‌سازد؛ برای دیتابیس واقعی اجرا نکنید. خروجی فرمان مشخصات حساب‌های نمایشی را نشان می‌دهد.

## نشانی‌ها

- فروشگاه: http://localhost:5173
- مدیریت فروشگاه: http://localhost:5173/manage/login
- Django Admin: http://localhost:8000/admin/
- سلامت: http://localhost:8000/api/health/
- Swagger: http://localhost:8000/api/docs/ (فقط DEBUG)
- Schema: http://localhost:8000/api/schema/ (فقط DEBUG)

## تنظیمات

`.env.example` الگوی توسعه و `.env.production.example` الگوی تولید است. `POSTGRES_*` اتصال دیتابیس، `REDIS_URL` اتصال صف، `CORS_ALLOWED_ORIGINS` و `CSRF_TRUSTED_ORIGINS` مبداهای مجاز، `FRONTEND_BASE_URL` نشانی فرانت و `VITE_API_BASE_URL` نشانی API هنگام build را تعیین می‌کنند. در Compose توسعه، میزبان DB و Redis برای کانتینرها تنظیم می‌شود. `SMS_ADAPTER=console` و `PAYMENT_ADAPTER=fake` فقط توسعه‌اند. جزئیات تولید در [استقرار](DEPLOYMENT.md).

## توقف

`docker compose down` کانتینرها را متوقف می‌کند و volumeها را نگه می‌دارد. از `down -v` بدون بکاپ استفاده نکنید؛ دیتابیس و رسانه محلی حذف می‌شوند.

## بدون Docker

نیازمند Python 3.13، PostgreSQL 17، Redis 7، Node 22 و npm 10 است. DB و Redis را جداگانه اجرا کنید. متغیرهای `.env` را در محیط فرایند بارگذاری کنید؛ `POSTGRES_HOST=127.0.0.1`، `REDIS_URL=redis://127.0.0.1:6379/0` و `DJANGO_SETTINGS_MODULE=config.settings.development` را تنظیم کنید. نام و رمز DB باید با PostgreSQL محلی یکسان باشد.

```powershell
cd backend
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements/development.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

در ترمینال‌های جدا با همان محیط و از `backend`، `celery -A config worker -l info` و `celery -A config beat -l info` را اجرا کنید. در `frontend` با `npm ci` وابستگی‌ها را نصب و `npm run dev` را اجرا کنید.
