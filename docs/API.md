# API فروشگاه

مسیرهای دامنه زیر `/api/v1/` قرار دارند. مسیر سلامت و مستندات OpenAPI زیر `/api/` هستند. فهرست زیر قرارداد HTTP را نشان می‌دهد؛ فیلدهای مدل مدیریت از serializerهای `backend/apps/management/views.py` و قراردادهای مشتری از `backend/apps/*/serializers/` قابل بررسی‌اند. Swagger در محیط توسعه در `/api/docs/` در دسترس است.

## احراز هویت و CSRF

توکن دسترسی در هدر `Authorization: Bearer <access>` ارسال می‌شود. فرانت‌اند آن را در حافظه نگه می‌دارد. refresh در کوکی HttpOnly با مسیر `/api/v1/auth/` قرار دارد. پیش از درخواست‌های POST مربوط به auth، با `GET auth/csrf/` کوکی CSRF را دریافت و مقدار آن را در هدر `X-CSRFToken` ارسال کنید. درخواست‌های مرورگر باید کوکی را نیز ارسال کنند (`withCredentials`). مبدا فرانت‌اند باید در تنظیمات CSRF و CORS مجاز باشد.

| مسیر | متد | ورودی | نتیجه |
|---|---|---|---|
| `auth/csrf/` | GET | — | `csrfToken` و کوکی CSRF |
| `auth/register/` | POST | `mobile`, `password`؛ نام و نام خانوادگی اختیاری | 202، `challenge_id`؛ نیازمند OTP |
| `auth/otp/verify/` | POST | `challenge_id` عددی، `code` شش‌رقمی | فعال‌سازی حساب و `access`؛ تنظیم کوکی refresh |
| `auth/otp/resend/` | POST | `challenge_id` | 202، شناسه چالش جدید؛ محدودیت ارسال مجدد |
| `auth/login/` | POST | `mobile`, `password` | `access` و کوکی refresh |
| `auth/staff-login/` | POST | `email`, `password` | ورود کارکنان؛ `access` و کوکی refresh |
| `auth/refresh/` | POST | کوکی refresh | `access` جدید و چرخش refresh |
| `auth/logout/` | POST | کوکی refresh در صورت وجود | 204؛ ابطال refresh و حذف کوکی |
| `auth/password-recovery/` | POST | `mobile` | 202؛ پاسخ عمومی برای جلوگیری از افشای وجود حساب |
| `auth/password-recovery/verify/` | POST | `mobile`, `code` | توکن بازیابی پس از تأیید |
| `auth/password-recovery/complete/` | POST | `recovery_token`, `password` | تغییر رمز و ابطال توکن‌های قبلی |

تمام POSTهای جدول CSRF می‌خواهند. کد OTP دو دقیقه اعتبار دارد، پس از پنج تلاش ناموفق قفل ۱۵ دقیقه‌ای اعمال می‌شود و فاصله ارسال مجدد حداقل ۶۰ ثانیه است. `development_otp` فقط در شرایط توسعه و در صورت ارائه توسط adapter ظاهر می‌شود. پاسخ 503 نشان‌دهنده در دسترس نبودن سرویس است.

| مسیر | متد | دسترسی و ورودی |
|---|---|---|
| `auth/me/` | GET/PATCH | کاربر واردشده؛ ویرایش `first_name`, `last_name`, `email` |
| `account/summary/` | GET | کاربر واردشده؛ خلاصه سفارش‌ها و نشانی پیش‌فرض |
| `account/password/` | POST | کاربر واردشده؛ `current`, `password`, `confirmation` |
| `addresses/` | GET/POST | نشانی‌های کاربر؛ ایجاد نشانی |
| `addresses/{public_id}/` | GET/PUT/PATCH/DELETE | فقط مالک نشانی |

فیلدهای نشانی: `recipient_name`, `recipient_mobile`, `province`, `city`, `postal_code`, `full_address`, `building_number`؛ `unit`, `delivery_note`, `is_default` نیز قابل ارسال‌اند. کد پستی ده‌رقمی است. شناسه عمومی و زمان ایجاد فقط خواندنی‌اند.

## کاتالوگ عمومی

| مسیر | متد | نتیجه |
|---|---|---|
| `categories/` | GET | دسته‌های فعال |
| `categories/{slug}/` | GET | جزئیات دسته |
| `products/` | GET | محصولات فعال در دسته فعال |
| `products/{slug}/` | GET | جزئیات محصول، تصاویر و تنوع‌ها |
| `store/contact/` | GET | اطلاعات تماس فروشگاه |

پارامترهای `products/`: `search` (نام، توضیح، خاستگاه و یادداشت طعمی)، `category` (slug)، `featured=true`، `origin`، `roast_level`، `processing_method`، `min_price` و `max_price` (ریال)، `ordering` (name، created_at، min_price_rial؛ پیشوند `-` برای نزولی). بازه قیمت روی تنوع فعال اعمال می‌شود. مبلغ‌ها مضرب ۱۰ ریال‌اند. صفحه‌بندی با `page` و `page_size` (حداکثر ۱۰۰) انجام می‌شود.

## سبد و سفارش

همه مسیرهای این بخش نیازمند احراز هویت‌اند. سبد متعلق به کاربر است؛ افزودن به سبد موجودی را رزرو نمی‌کند.

| مسیر | متد | بدنه |
|---|---|---|
| `cart/` | GET | —؛ اقلام، قیمت فعلی و جمع |
| `cart/` | POST | `variant_id`, `quantity`؛ تعداد ۱ تا ۱۰ |
| `cart/` | PATCH | `item_id`, `quantity` |
| `cart/` | DELETE | `item_id` |
| `checkout/summary/` | GET | —؛ اقلام، هزینه ارسال، تغییر قیمت و `cart_fingerprint` |
| `checkout/` | POST | `address_id`, `cart_fingerprint`؛ هدر `Idempotency-Key` |
| `orders/` | GET | تاریخچه صفحه‌بندی‌شده کاربر |
| `orders/{order_number}/` | GET | سفارش، پرداخت‌ها و اطلاعات ارسال |

نمونه افزودن به سبد:

```json
{"variant_id": 12, "quantity": 2}
```

برای checkout ابتدا خلاصه را دریافت کنید. `address_id` شناسه UUID نشانی کاربر و `cart_fingerprint` مقدار ۶۴ کاراکتری خلاصه است. در صورت تغییر قیمت، پس از تأیید کاربر `confirm_price_changes: true` و `confirmed_prices` را ارسال کنید؛ کلیدهای این شیء شناسه تنوع به صورت رشته و مقدار آن قیمت فعلی ریالی است. برای تکرار همان درخواست از همان کلید idempotency استفاده کنید؛ برای درخواست متفاوت کلید جدید بسازید.

```json
{"address_id":"550e8400-e29b-41d4-a716-446655440000","cart_fingerprint":"<fingerprint-from-summary>","confirm_price_changes":true,"confirmed_prices":{"12":2500000}}
```

موفقیت checkout با 201 و snapshot سفارش پاسخ داده می‌شود. خطای 409 با کد `price_changed` جزئیات تغییر قیمت را برمی‌گرداند؛ `checkout_unavailable` شامل نبود موجودی یا تنظیمات نامعتبر است. خلاصه را دوباره دریافت کنید. رزرو موجودی در تراکنش checkout انجام می‌شود.

## پرداخت

| مسیر | متد | دسترسی و ورودی |
|---|---|---|
| `payments/initiate/` | POST | مالک سفارش؛ `order_number` و هدر `Idempotency-Key` |
| `payments/callback/` | POST | درگاه؛ `reference`, `event_id` و احراز اصالت توسط adapter |
| `payments/dev-complete/` | POST | فقط DEBUG و مالک پرداخت؛ `attempt_id`, `outcome` |

شروع پرداخت `attempt_id`، `status` و `redirect_url` برمی‌گرداند. مقدار `outcome` در شبیه‌ساز یکی از `success`، `failure` یا `unknown` است. نتیجه نامشخص وارد reconciliation می‌شود؛ بازگشت مرورگر تأیید پرداخت نیست. بدون درگاه واقعی، پرداخت تولید در دسترس نیست. پاسخ‌های 409 برای تعارض قواعد و 503 برای عدم دسترسی به درگاه استفاده می‌شوند.

## مدیریت فروشگاه

پیشوند `manage/` به `/api/v1/` اضافه می‌شود. همه مسیرها به حساب فعال staff نیاز دارند؛ `staff/` فقط برای superuser است. شناسه جزئیات در انتهای مسیر با `/` قرار می‌گیرد.

| منبع | عملیات |
|---|---|
| `overview/` | GET؛ آمار فروش، سفارش، مشتری و موجودی |
| `settings/` | GET/PATCH؛ `contact` و `fee_rial` |
| `categories/`، `products/`، `variants/` | GET/POST؛ جزئیات GET/PUT/PATCH/DELETE |
| `images/` | GET/POST؛ جزئیات GET/PUT/PATCH/DELETE؛ آپلود multipart |
| `stock/` | GET/POST؛ جزئیات GET/PUT/PATCH؛ `reserved_quantity` فقط خواندنی |
| `orders/` | GET؛ جزئیات با `order_number`؛ POST `orders/{order_number}/transition/` |
| `customers/` | GET؛ جزئیات با `public_id`؛ GET `customers/{public_id}/orders/`؛ POST `customers/{public_id}/activate/` |
| `payments/` | GET فهرست و جزئیات؛ مشاهده وضعیت و استثنا |
| `staff/` | GET/POST؛ جزئیات GET/PUT/PATCH با `public_id` |

تغییر وضعیت سفارش: `status` و `reason`؛ برای `shipped` همچنین `carrier` و `tracking`. لغو سفارش پرداخت‌نشده تنها پس از پایان پنجره رزرو و نبود پرداخت موفق یا نامشخص مجاز است. تغییر وضعیت پرداخت از طریق این API انجام نمی‌شود. فعال/غیرفعال کردن مشتری با `{"is_active":false}` یا `true` است. برای تغییر موجودی، رکورد موجود را PATCH کنید؛ POST برای تنوع دارای موجودی رد می‌شود. حذف محافظت‌شده ممکن است 409 و وجود موجودی فیزیکی یا رزروشده برای حذف تنوع 400 برگرداند.

## خطاها

خطاهای دامنه معمولاً به شکل `{"error":{"code":"...","message":"..."}}` هستند. خطاهای اعتبارسنجی می‌توانند جزئیات فیلدها را نیز داشته باشند. 400 ورودی نامعتبر، 401 احراز هویت نامعتبر، 403 عدم مجوز یا CSRF، 404 منبع ناموجود، 409 تعارض وضعیت، 429 محدودیت نرخ و 503 عدم دسترسی سرویس را بررسی کنید. برای خطای 401 توکن را با refresh تمدید کنید؛ درخواست‌های پرداخت و checkout را با همان کلید idempotency تکرار کنید.
