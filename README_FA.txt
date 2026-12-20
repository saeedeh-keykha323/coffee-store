پچ ورود مدیر Django Admin با ایمیل و بدون شماره موبایل

محتوا:
- backend/apps/accounts/models.py
- backend/apps/accounts/admin.py
- backend/apps/accounts/backends.py (فایل جدید)
- backend/apps/accounts/management/commands/createsuperuser.py (دستور جدید/جایگزین)
- backend/apps/accounts/migrations/0006_admin_email_login.py (Migration جدید)
- backend/apps/accounts/tests/test_admin_email_login.py (تست‌های جدید)
- backend/config/settings/AUTHENTICATION_BACKENDS.patch.txt (راهنمای یک خط تنظیمات)

نکات مهم:
1) این پچ را روی نسخه فعلی مخزن در شاخه develop اعمال کن؛ کل ZIP پروژه را جایگزین نکن.
2) Dockerfileها، composeها، فایل‌های env، دیتابیس، Volumeها و سایر سرویس‌ها در این پچ وجود ندارند و تغییر نمی‌کنند.
3) فیلد mobile برای حساب مدیر می‌تواند NULL باشد؛ حساب‌های مشتری همچنان هنگام ساخت باید mobile داشته باشند.
4) USERNAME_FIELD عمداً همان mobile باقی می‌ماند تا شناسه داخلی و مسیر ورود مشتری تغییر نکند. فرم ورود Django Admin ایمیل را نمایش می‌دهد و backend ایمیل را فقط برای حساب staff می‌پذیرد.
5) دستور استاندارد createsuperuser با دستور اختصاصی پروژه جایگزین شده است؛ این دستور فقط ایمیل و رمز عبور می‌خواهد و شماره موبایل نمی‌پرسد.
6) پیش از اجرای Migration در محیط محلی، از دیتابیس PostgreSQL بکاپ بگیر.
7) Superuser قدیمی را فعلاً حذف نکن. ابتدا Migration را اجرا و مدیر جدید را با createsuperuser بساز؛ ورود به /admin/ را آزمایش کن؛ سپس در صورت اطمینان مدیر قدیمی را حذف کن.

تنظیم لازم:
فایل backend/config/settings/base.py را باز کن و این خط را بلافاصله بعد از AUTH_USER_MODEL اضافه کن:
AUTHENTICATION_BACKENDS = ['apps.accounts.backends.StoreAuthenticationBackend']

دستورهای پس از کپی فایل‌ها:
- docker compose exec backend python manage.py check
- docker compose exec backend python manage.py makemigrations --check --dry-run
- docker compose exec backend python manage.py migrate
- docker compose exec backend python manage.py createsuperuser
  اکنون باید فقط ایمیل و رمز عبور بخواهد؛ شماره موبایل درخواست نمی‌شود.
- docker compose exec backend python manage.py test apps.accounts.tests.test_admin_email_login
- docker compose exec backend python manage.py test apps.accounts

برای اجرای غیرتعاملی دستور ساخت مدیر، متغیرهای DJANGO_SUPERUSER_EMAIL و DJANGO_SUPERUSER_PASSWORD و گزینه --noinput پشتیبانی می‌شوند.

توجه: این محیط به Docker و دیتابیس محلی کاربر متصل نیست؛ تست‌های Django و Migration روی سیستم کاربر اجرا و تأیید نشده‌اند. بررسی ZIP و تجزیه نحوی فایل‌های Python انجام شده است.
