# Database Schema Inventory

PostgreSQL is the authoritative data store. Internal primary keys are BIGINT. User and Address additionally have UUID public identifiers; no other entity receives an approved UUID public identifier.

| App | Model | Key relationships | Integrity / lifecycle notes |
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

## Migration graph

Current migration files are present in each of the seven apps. The graph is designed around `accounts` as the custom user app, `catalog` as the product root, `orders` depending on accounts/catalog, and inventory/payments/shipping depending on orders where needed. The repository currently contains 29 migration files across the seven apps. Phase 2 added migrations `accounts.0003_otp_source_ip_index`, `accounts.0004_otp_lockout_window`, `accounts.0005_otp_created_at_default`, `inventory.0002_reservation_movement_constraints`, `inventory.0003_reservation_created_at_default`, `orders.0004_orderitem_quantity_range`, `orders.0005_order_idempotency_fingerprint`, `payments.0003_payment_attempt_status_history`, and `payments.0004_unique_gateway_reference`. Phase 3 added `catalog.0003_variant_price_rial_constraint`, `cart.0003_cart_price_snapshot_rial_constraint`, `orders.0006_money_rial_constraints`, `payments.0005_payment_amount_rial_constraint`, `shipping.0003_single_configured_shipping_fee`, and `shipping.0004_shipping_fee_rial_constraint`. The graph has not been checked by Django's migration loader or `makemigrations --check` because Django is not installed in the active environment.

## Transaction boundaries

- Checkout: order, order items, stock reservation and cart clearing are one atomic database operation.
- Stock reservation/commit/release: row locks and atomic transactions; stock rows are locked in stable variant/stock order.
- Payment result: Order is locked before PaymentAttempt; event and state changes are atomic.
- Expiry: Order is locked before attempts; active attempts are converted to reconciliation and never treated as terminal failure.
- Manual payment resolution: Order, PaymentAttempt, then exception are locked in that order.

## Known schema verification work

- Execute `python manage.py makemigrations --check --dry-run` and `python manage.py migrate --plan` with Django installed.
- Execute PostgreSQL constraint and concurrent-transaction tests; SQLite cannot prove row-level lock behavior.
- Execute the newly added Rial-multiple-of-ten constraints and the single-configured-shipping-fee migration on a clean PostgreSQL database; migrations deliberately fail if legacy data violates the policy and never round existing values.
