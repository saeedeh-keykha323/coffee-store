# تست و بررسی

از ریشه پروژه با سرویس‌های در حال اجرا:

```powershell
docker compose config
docker compose ps
docker compose exec backend python manage.py check
docker compose exec backend python manage.py makemigrations --check --dry-run
docker compose exec backend python manage.py migrate --plan
docker compose exec backend python manage.py test
docker compose exec frontend npm run typecheck
docker compose exec frontend npm test
docker compose exec frontend npm run build
docker compose run --rm --no-deps --entrypoint ruff backend check .
```

برای تست تراکنش و قفل از PostgreSQL استفاده کنید، نه SQLite. تست‌های بک‌اند از Django TestCase/unittest و تست‌های فرانت از Vitest و React Testing Library استفاده می‌کنند. تست محدود دامنه:

```powershell
docker compose exec backend python manage.py test apps.orders.tests apps.inventory.tests apps.payments.tests
```

## بررسی دستی

ثبت‌نام و OTP، ورود/خروج و بازیابی رمز، فیلتر و جزئیات محصول، سبد و checkout، پرداخت آزمایشی، سفارش‌ها و پنل مدیریت را در مرورگر بررسی کنید. با حساب مشتری، دسترسی به API مدیریت باید رد شود. در مدیریت ساخت/ویرایش/حذف محصول و تصویر و محدودیت حذف وابستگی‌ها را جداگانه آزمایش کنید. OTP و پرداخت آزمایشی فقط در DEBUG هستند.

## بررسی خطاها

برای مشاهده لاگ‌ها از `docker compose logs --tail 100 backend` یا نام سرویس مربوط استفاده کنید. تست‌های هم‌زمانی به PostgreSQL نیاز دارند. برای اجرای مجدد یک دامنه، نام ماژول تست را به دستور `manage.py test` اضافه کنید.

از `docker compose down -v` برای رفع خطا استفاده نکنید؛ این دستور volumeهای داده را حذف می‌کند.

## تست دامنه‌ها

برای محدود کردن اجرا به یک بخش، از نام ماژول تست استفاده کنید:

```powershell
docker compose exec backend python manage.py test apps.accounts.tests
docker compose exec backend python manage.py test apps.catalog.tests apps.cart.tests
docker compose exec backend python manage.py test apps.management
docker compose exec backend python manage.py test apps.orders.tests.test_checkout_and_payment_workflows
```

در تست‌های API، پاسخ‌های عدم مجوز، مالکیت منابع، CSRF و idempotency را نیز بررسی کنید. نتیجه موفق تست واحد به‌تنهایی تأیید اتصال واقعی پیامک یا پرداخت نیست.
