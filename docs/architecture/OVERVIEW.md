# Architecture Overview

This document describes the repository as implemented, not a claim of runtime verification. The authoritative design constraints remain the two v1.1 documents in `docs/source/`.

## Runtime components

- **React/Vite/TypeScript:** Persian RTL storefront. Access JWT is held in React memory; the browser sends the refresh cookie automatically.
- **Django/DRF:** Public catalog, account, cart, checkout, order and payment APIs. Django Admin is the only MVP administration interface.
- **PostgreSQL:** Authoritative persistence for accounts, product catalog, carts, stock, reservations, orders, payment attempts/events and audit records.
- **Redis/Celery:** OTP delivery task dispatch, safe reservation expiry and payment reconciliation. Redis is not authoritative business storage. Development Redis is ephemeral; production Redis uses AOF (`appendfsync everysec`) on a persistent volume. Celery uses late acknowledgements, worker-lost rejection, one-message prefetch and JSON-only task payloads. OTP task messages contain only a challenge identifier; the challenge receives a two-minute validity window when the worker generates the code, and plaintext stays in worker memory while sending.
- **Development adapters:** Console/development OTP exposure and fake payment are restricted to `DEBUG=True`.
- **Production adapters:** Real SMS/payment providers are intentionally unselected. Production remains unavailable for OTP-dependent and payment-dependent live operations until adapters and credentials are configured.

## Domain boundaries

| Django app | Responsibility | Primary models / service boundaries |
|---|---|---|
| `accounts` | Custom mobile-based user, OTP, password recovery, JWT, addresses | `User`, `Address`, `OTPChallenge`, `RecoveryGrant` |
| `catalog` | Categories, products, product-specific attributes, variants and images | `Category`, `Product`, `ProductVariant`, `ProductImage` |
| `cart` | Persistent authenticated cart and quantity rules | `Cart`, `CartItem`, `add_item` |
| `inventory` | Physical/reserved stock, reservations, movements, safe expiration | `Stock`, `Reservation`, `StockMovement` |
| `orders` | Checkout, immutable order-time snapshots, order lifecycle and audit | `Order`, `OrderItem`, `OrderStatusHistory` |
| `payments` | Independent payment-attempt lifecycle, gateway contract, events and exceptions | `PaymentAttempt`, `PaymentAttemptStatusHistory`, `PaymentEvent`, `PaymentException` |
| `shipping` | Fixed configurable nationwide shipping fee, shipment metadata and store contact | `ShippingConfiguration`, `Shipment`, `StoreContactSettings` |

## Critical transaction and lock order

The payment and inventory workflows serialize on the Order row. Workflows that need both an Order and PaymentAttempt must lock **Order first, then PaymentAttempt**, followed by reservations and stock rows. This is the lock order used by payment result application, expiry and manual payment resolution to reduce deadlock risk.

Checkout runs inside a database transaction, locks the customer and cart, snapshots item prices/address/shipping fee, creates order items, reserves stock under stock-row locks and clears the cart only after successful reservation. A failed transaction rolls back the order, reservation and cart mutation together.

Payment initiation persists an `Initiation Pending` attempt before external network I/O. The gateway call is made outside the database transaction. An unknown transport outcome moves the attempt and active reservations into reconciliation; it is never treated as a verified failure.

## Identifiers and money

- BIGINT internal primary keys remain the default.
- UUID public identifiers are used only for User and Address.
- Public order numbers use the `CF-` prefix and random non-sequential suffix; the sequential Order primary key is not exposed by order APIs.
- Authoritative money is integer Rial; customer display is integer Toman. Valid amounts are non-negative multiples of 10 Rial. Floating-point monetary arithmetic is prohibited.

## Deployment boundary

`compose.yaml` is the development topology. `compose.prod.yaml` is the production topology and exposes the frontend reverse proxy on HTTP port 80. Production must be placed behind an HTTPS-terminating proxy/load balancer before public launch. Production media uses S3-compatible storage. Production settings fail closed on placeholder secrets, default database passwords, wildcard hosts/origins, placeholder bucket names and non-HTTPS frontend URLs.

## Verification caveat

The active execution environment lacks Django/DRF/Celery/psycopg packages and Docker. See `docs/audit/requirement-traceability-matrix.md` and `docs/operations/VERIFICATION.md` for executed and blocked checks. Static source review is not a substitute for PostgreSQL concurrency tests or full application startup.


## URL, service, and frontend module boundaries

- `config/urls.py` composes the seven app-owned URL modules; each domain app owns its route registrations. Inventory currently has no customer-facing endpoint and exposes an empty `urlpatterns` intentionally.
- Cart business logic is in `apps/cart/services/cart.py`; the old same-name module/package collision has been removed.
- All API endpoints are class-based DRF views or ViewSets. Helper functions are confined to services, selectors, and tasks.
- Frontend pages are grouped by domain under `src/pages/`; `src/routes/AppRoutes.tsx` owns the route table. `src/pages/Pages.tsx` is a compatibility export barrel.
- Frontend API transport and refresh logic live in `src/services/api/client.ts`; auth and catalog/account/cart/checkout/orders/payments/shipping clients are separate modules.
- `useRequest` keys represent all request inputs; request functions are invoked when the key changes.

## Shipping and monetary integrity

A partial unique constraint enforces exactly one `ShippingConfiguration` row with `is_configured=True`. Checkout selects only that configured row. Existing duplicate configured rows are normalized by a data migration that retains the most recently updated row; no historical order snapshot is changed. All persisted Rial values in catalog, cart snapshots, orders, payment attempts, and shipping fees are guarded by database constraints requiring multiples of 10 Rial. Migrations reject invalid legacy amounts rather than rounding.

## Structured logs and OTP delivery payload

Application logs are JSON formatted to stdout. Retention is a deployment responsibility and must be configured for at least 30 days. OTP delivery tasks carry only the challenge ID; plaintext OTP values are not put into Redis task arguments. The worker creates the OTP, persists only its HMAC digest, and sends the value directly to the configured adapter.
