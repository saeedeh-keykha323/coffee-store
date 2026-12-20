# ساختار پایگاه داده

PostgreSQL محل ذخیره داده‌های مرجع است. کلیدهای داخلی BIGINT هستند. کاربر و نشانی شناسه عمومی UUID دارند.

| اپلیکیشن | مدل | روابط | قواعد و چرخه عمر |
|---|---|---|---|
| accounts | `User` | Custom `AbstractUser`; one-to-many addresses/orders | Unique normalized mobile; UUID `public_id`; phone verification and active flags |
| accounts | `Address` | FK User (`CASCADE`) | UUID public identifier; partial unique constraint permits one default address per user |
| accounts | `OTPChallenge` | No FK; keyed by mobile and purpose | HMAC-SHA256 digest only; exact 2-minute lifetime from recorded created_at; five-attempt limit; 15-minute lockout measured from the fifth invalid attempt; purpose-bound; source IP; single-use timestamps; PostgreSQL advisory locks serialize issuance; source-IP/time index; Celery broker carries challenge ID only (worker generates code before delivery) |
| accounts | `RecoveryGrant` | FK User (`CASCADE`) | Unique token hash; expiry and consumption timestamp |
| catalog | `Category` | One-to-many products | Unique name and slug; deactivation flag |
| catalog | `Product` | FK Category (`PROTECT`) | Structured coffee/accessory fields; unique slug; active/featured flags |
| catalog | `ProductImage` | FK Product (`CASCADE`) | Conditional unique primary image per product; JPEG/PNG/WebP and 5 MB validation in model clean path |
| catalog | `ProductVariant` | FK Product (`PROTECT`); one-to-one Stock | Unique SKU; variant Rial price; active flag; model clean and DB check constraint require non-negative multiples of 10 Rial |
| cart | `Cart` | One-to-one User (`CASCADE`) | One persistent cart per customer |
| cart | `CartItem` | FK Cart (`CASCADE`), FK ProductVariant (`PROTECT`) | Unique cart/variant; quantity check 1–10; price-at-add snapshot for change detection; DB constraint requires null or multiple of 10 Rial |
| inventory | `Stock` | One-to-one ProductVariant (`PROTECT`) | Physical and reserved quantities; DB check reserved <= physical |
| inventory | `Reservation` | FK Order (`PROTECT`), FK Stock (`PROTECT`) | Quantity check 1–10; created_at and expires_at share one timestamp origin for an exact 15-minute reservation window; active/committed/released/reconciliation state |
| inventory | `StockMovement` | FK Stock (`PROTECT`), optional actor User (`PROTECT`) | Append-only operational audit record with reason and non-zero signed quantity |
| orders | `Order` | FK User (`PROTECT`) | Unique `CF-` public order number; user/key unique idempotency; SHA-256 request fingerprint for cart/prices/shipping/address/price confirmation; item+shipping total check; DB checks require all stored order amounts to be multiples of 10 Rial; address snapshot; independent status |
| orders | `OrderItem` | FK Order (`PROTECT`), FK ProductVariant (`PROTECT`) | Product/variant/SKU/price/quantity snapshots; quantity 1–10 and line-total checks; unit and line amounts must be multiples of 10 Rial |
| orders | `OrderStatusHistory` | FK Order (`PROTECT`), optional actor User (`PROTECT`) | Previous/new status, reason, actor and timestamp; admin read-only |
| payments | `PaymentAttempt` | FK Order (`PROTECT`) | Unique order/attempt number; global unique idempotency key; conditional unique non-empty gateway reference; attempt number check 1–3; amount must be a multiple of 10 Rial; separate payment state |
| payments | `PaymentEvent` | FK PaymentAttempt (`PROTECT`) | Unique event key and payload digest for callback/reconciliation idempotency |
| payments | `PaymentAttemptStatusHistory` | FK PaymentAttempt (`PROTECT`), optional actor User (`PROTECT`) | Append-only previous/new payment state, reason, actor and timestamp; existing attempts receive a migration-time state snapshot |
| payments | `PaymentException` | One-to-one PaymentAttempt (`PROTECT`), optional resolver User (`PROTECT`) | Manual escalation and resolution evidence; no automatic refund |
| shipping | `ShippingConfiguration` | Standalone configuration records | Fixed Rial fee and configured flag; conditional unique constraint permits only one configured row; fee must be a multiple of 10 Rial; order snapshots preserve old fee |
| shipping | `Shipment` | One-to-one Order (`PROTECT`) | Carrier/tracking and shipment/delivery timestamps |
| shipping | `StoreContactSettings` | Standalone contact settings | Admin-managed store contact information |


## Migration و تراکنش

هر اپلیکیشن migrationهای خود را دارد. برای بررسی تغییر مدل و برنامه اجرا از `makemigrations --check --dry-run` و `migrate --plan` استفاده کنید.

ثبت سفارش، رزرو و پاک‌سازی سبد در تراکنش انجام می‌شوند. در پرداخت ابتدا سفارش و سپس تلاش پرداخت قفل می‌شود. نتیجه نامشخص به بررسی مجدد می‌رود و موجب آزادسازی خودکار موجودی نمی‌شود. جزئیات جریان‌ها در [معماری](ARCHITECTURE.md) آمده است. قفل‌گذاری به PostgreSQL نیاز دارد.
