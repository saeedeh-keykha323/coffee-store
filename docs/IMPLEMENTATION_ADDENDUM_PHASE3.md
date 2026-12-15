# Coffee Store — Controlled Implementation Addendum (Phase 3)

**Date:** 2026-12-14  
**Baseline:** Approved Business Analysis Guide v1.1 and Technical Architecture v1.1.  
**Purpose:** Record implementation-level corrections without reopening or changing approved business decisions.

## 1. Decision preservation

The two v1.1 source documents in `docs/source/` are preserved unchanged and remain authoritative. Phase 3 does not change the selected stack, seven-app domain split, Persian RTL scope, authentication policy, 15-minute standard reservation, 15-minute normal payment deadline, three-attempt payment limit, unknown-payment hold/reconciliation policy, integer Rial/Toman policy, fixed shipping policy, excluded guest cart/checkout, Django Admin-only MVP administration, or the intentionally unselected SMS/payment providers.

## 2. Backend corrections

1. Resolved the `cart/services.py` and `cart/services/` import collision by placing cart services in `apps/cart/services/cart.py` and exporting the public functions from the package.
2. Added app-owned URL modules for all seven domain apps. The central URLconf is now a composition layer. `SimpleRouter` is used to avoid duplicate API-root routes.
3. Corrected the checkout API boundary so the validated `cart_fingerprint` reaches `create_order`; stale-cart and idempotency fingerprint checks now execute on the actual API path.
4. Enforced a single configured shipping fee using a partial unique constraint and a data migration that retains the latest configured record. Checkout reads only the configured record.
5. Added database-level multiple-of-10 Rial constraints for all persisted monetary fields. Migrations explicitly reject legacy invalid amounts and never round them.
6. Removed plaintext OTP and mobile from Celery task arguments. A task receives only the OTP challenge ID; the worker generates the code, stores only the HMAC digest, and sends the code from memory.
7. Narrowed exception handling in catalog stock serialization and order shipment retrieval. Added DEBUG-only media URL serving.
8. Authenticated payment callbacks before looking up gateway references to prevent unauthenticated reference probing.
9. Configured production Redis AOF (`appendfsync everysec`) with a persistent volume; Celery now uses late acknowledgements, worker-lost rejection, one-message prefetch, JSON-only serialization and a visibility timeout. Financial reconciliation still rescans PostgreSQL state.
10. Added JSON structured logging to stdout.
11. Moved cross-domain regression suites under installed Django apps so the default `python manage.py test` discovers them.

## 3. Frontend corrections

1. Split the large page module into domain-oriented page modules and retained `Pages.tsx` as a compatibility export barrel.
2. Moved route composition into `src/routes/AppRoutes.tsx`; `App.tsx` now composes providers and routes.
3. Split API transport/refresh logic from authentication and domain clients for catalog, account, cart, checkout, orders, payments and shipping.
4. Migrated critical writes and page data loads to the domain clients while preserving existing routes and Persian RTL user-facing behavior.
5. Added a dedicated `typecheck` script and exact-pinned direct package versions.

## 4. Database and migration changes

The original migration history is preserved. Phase 3 appends six migrations:

- `catalog.0003_variant_price_rial_constraint`
- `cart.0003_cart_price_snapshot_rial_constraint`
- `orders.0006_money_rial_constraints`
- `payments.0005_payment_amount_rial_constraint`
- `shipping.0003_single_configured_shipping_fee`
- `shipping.0004_shipping_fee_rial_constraint`

Total current migration files: 29 across the seven apps. The Django migration loader and PostgreSQL application have not been executed in this environment.

## 5. Test additions and preservation

New tests cover app URL module availability, cart service package import, route resolution, checkout fingerprint propagation, OTP task payload minimization, shipping singleton behavior, and database money/stock constraints. Existing cross-domain tests were moved into app test packages without deleting their assertions.

Test-first work was authored for the new behavior. Because Django is not installed here, the RED and GREEN runtime cycles could not be executed; the tests remain unverified until run in the provisioned environment.

## 6. Dependency and infrastructure boundary

- Backend requirements remain exact-pinned.
- Frontend direct dependencies are exact-pinned and Node/npm engine ranges are declared.
- `frontend/package-lock.json` could not be generated because the npm registry hostname failed DNS resolution (`EAI_AGAIN`). The Docker build uses `npm ci` if a lockfile exists and falls back to `npm install` only while it is absent. Generate and commit the lockfile on a network-enabled machine before deterministic deployment.
- Docker, PostgreSQL, Redis, Celery runtime, S3, real SMS and real payment integrations remain unverified or intentionally unconfigured.

## 7. Non-claims

This addendum does not claim end-to-end application startup, Django system-check success, PostgreSQL concurrency correctness, frontend typecheck/build success, Docker runtime success, S3 upload success, real SMS delivery, real gateway payment verification, 30-day log retention, monthly backup restoration, or production readiness.
