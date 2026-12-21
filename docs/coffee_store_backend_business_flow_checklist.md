# Coffee Store — Backend Business Flow Checklist

**Baseline:** `docs/source/business/coffee_business_fa.md` and `docs/source/architecture/coffee_architecture_fa.md`, v1.1, in the supplied repository. Final policies in business section 19 take precedence over earlier text.

**Purpose:** Verify business flows against the actual backend and database, not merely endpoint existence. This is a checklist, not a completed audit. No API, PostgreSQL, Docker or provider tests were executed. All implementation statuses start **NOT VERIFIED**.

## Scope

B2C single-vendor coffee and related accessories; catalog, accounts, OTP, cart, addresses, checkout, inventory, payment, reconciliation, order lifecycle, shipping and Django Admin. Excludes wholesale, multiple vendors/warehouses, promotions, automatic refunds, automatic carrier integration, advanced accounting, reviews and loyalty.

## Evidence and status

For each flow record model/migration, service, URL/view/serializer and permission, database constraint/transaction, test result and exact file/line references. Record environment and test command. Static evidence alone is not a runtime PASS.

- PASS: executed behavior and side effects verified.
- PARTIAL: implementation exists but essential rule missing.
- FAIL: executed behavior violates requirement.
- MISSING: no implementation found after source inspection.
- NOT VERIFIED: insufficient evidence.
- DECISION REQUIRED: unresolved business policy.

P0 = critical financial, ownership or integrity risk; P1 = normal acceptance priority.

## A. Accounts and identity

### CS-01 — Registration and verification [P1]

**Steps:** Register with valid mobile and password; verify OTP; repeat with duplicate mobile.

**Expected:** Account activates only after valid verification; duplicate verified mobile does not create another account.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-02 — OTP limits and expiry [P0]

**Steps:** Try expired, reused and incorrect codes; resend before cooldown and exceed hourly limits.

**Expected:** Six-digit code valid for two minutes; five failures trigger 15-minute lockout; 60-second resend cooldown; hourly limits 5 per mobile and 10 per IP.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-03 — Registration retry [P1]

**Steps:** Repeat registration for an unverified account and simulate SMS failure.

**Expected:** No silent password change or activation on delivery failure; resend remains limited.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-04 — Login and logout [P1]

**Steps:** Login with mobile and password; refresh and logout; retry revoked refresh.

**Expected:** Valid credentials issue tokens; refresh rotates; logout revokes refresh and clears cookie.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-05 — Password recovery [P0]

**Steps:** Request recovery for existing and nonexistent mobile; verify code and complete reset; reuse token.

**Expected:** Public response does not disclose account existence; valid one-time recovery changes password and revokes prior tokens.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-06 — Profile and addresses [P1]

**Steps:** Update allowed profile fields; create, edit, delete and set default address.

**Expected:** Only owner can access records; at most one default address; validate required address fields.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-07 — Ownership and role boundaries [P0]

**Steps:** Request another customer's addresses, cart and orders; attempt management operations as customer.

**Expected:** Access denied without private data disclosure; management restricted to authorized staff.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

## B. Catalog and administration

### CS-08 — Public catalog [P1]

**Steps:** Browse categories, products and product details as guest; inspect inactive items.

**Expected:** Only active eligible catalog content is publicly exposed; out-of-stock items may be displayed but not purchased.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-09 — Search and filters [P1]

**Steps:** Search by name and origin; filter category, roast and price; sort and paginate.

**Expected:** Results respect filters and active variants; price range uses Rial and pagination limits.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-10 — Product and variant management [P1]

**Steps:** Create product, category and variants; duplicate SKU; disable product with order history.

**Expected:** Unique SKU; valid price and stock; historical products are deactivated rather than permanently removed.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-11 — Images [P1]

**Steps:** Upload supported and invalid images; set primary image.

**Expected:** JPEG, PNG, WebP only, actual file type checked, maximum 5 MB; primary image rule enforced.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-12 — Stock adjustment [P0]

**Steps:** Adjust variant stock with and without reason; try negative stock and concurrent checkout.

**Expected:** Authorized adjustment requires reason and audit record; no negative or oversold stock.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-13 — Store settings [P1]

**Steps:** Configure fixed shipping fee and contact information; attempt checkout without valid fee.

**Expected:** Valid fee is applied; checkout unavailable until fee configured.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

## C. Cart and checkout

### CS-14 — Authenticated cart [P1]

**Steps:** Attempt guest cart; add, update and remove variants as customer; logout and login.

**Expected:** Guest cart unavailable; customer cart persists after logout; no stock reservation on add.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-15 — Cart limits [P1]

**Steps:** Add inactive, unavailable and excessive quantities; exceed ten units per variant.

**Expected:** Invalid quantity or unavailable variant rejected; maximum ten per variant.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-16 — Current cart prices [P1]

**Steps:** Change variant price after adding to cart; open cart and checkout.

**Expected:** Current price used and price change communicated before order placement.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-17 — Checkout eligibility [P0]

**Steps:** Attempt checkout as guest, unverified customer, with empty cart or missing address.

**Expected:** Rejected without order or reservation side effects.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-18 — Atomic order creation [P0]

**Steps:** Checkout valid cart with address and configured shipping fee; inject failure during persistence.

**Expected:** Order, items, snapshots and reservation commit together or roll back together.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-19 — Order idempotency [P0]

**Steps:** Repeat checkout with same key and payload; reuse key with different payload.

**Expected:** Same logical order on replay; conflicting payload rejected; no duplicate reservation.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-20 — Order snapshots [P0]

**Steps:** Change product price, address and shipping fee after order creation.

**Expected:** Order retains original item prices, address and shipping fee; total equals items plus shipping.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-21 — Money arithmetic [P0]

**Steps:** Use invalid non-multiple-of-ten Rial values and large valid prices.

**Expected:** Integer Rial only; invalid amounts rejected rather than rounded; display in Toman.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

## D. Inventory and reservation

### CS-22 — Last unit concurrency [P0]

**Steps:** Submit simultaneous checkouts for the last available unit on PostgreSQL.

**Expected:** At most one reservation succeeds; no oversell.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-23 — Reservation conversion [P0]

**Steps:** Confirm valid payment for reserved order; repeat confirmation.

**Expected:** Reservation converts to sale once; inventory remains consistent.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-24 — Unpaid expiry [P0]

**Steps:** Advance past 15-minute reservation and run expiry twice with confirmed negative outcome.

**Expected:** Eligible reservation released once; order expires according to policy.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-25 — Unknown payment at expiry [P0]

**Steps:** Expire reservation while provider outcome is unknown.

**Expected:** Do not release solely because time elapsed; retain until verified negative outcome or authorized safe decision.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-26 — Cancellation and restock [P0]

**Steps:** Admin cancels eligible order; repeat; consider shipped or paid order.

**Expected:** No automatic restock without resale approval; preserve payment history and manual handling for paid cancellation.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

## E. Payments and reconciliation

### CS-27 — Initiate payment [P0]

**Steps:** Start payment for own eligible order; tamper with client amount; request another customer's order.

**Expected:** Server computes amount from fixed order total; ownership and state checked; attempt recorded.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-28 — Payment attempt limit [P0]

**Steps:** Fail payment and retry within window; attempt fourth initiation or after deadline.

**Expected:** Maximum three attempts within 15 minutes; retry only when eligible.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-29 — Verified success [P0]

**Steps:** Simulate valid provider confirmation, including success without browser return.

**Expected:** Server-to-server verification required; payment and order state recorded once.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-30 — Invalid callback [P0]

**Steps:** Submit forged success, mismatched reference or amount.

**Expected:** No successful payment or stock conversion without valid provider verification.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-31 — Replay and concurrency [P0]

**Steps:** Deliver same verified result repeatedly and concurrently.

**Expected:** One effective payment and stock conversion; unique financial references.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-32 — Unknown outcome [P0]

**Steps:** Simulate timeout or indeterminate provider result.

**Expected:** Not treated as failure; order and stock remain protected; reconciliation scheduled.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-33 — Reconciliation schedule [P0]

**Steps:** Inspect retries immediately, at 1, 5 and 15 minutes, then every 30 minutes up to 24 hours.

**Expected:** Unresolved outcome escalates to admin after 24 hours, not automatic release.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-34 — Late success [P0]

**Steps:** Confirm payment after order expiry or cancellation.

**Expected:** No automatic reactivation; record result and escalate if fulfillment cannot be safely completed.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-35 — Provider unavailable [P1]

**Steps:** Run production configuration without real payment or SMS provider.

**Expected:** Controlled unavailable response; development simulator must not produce production success.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

## F. Order lifecycle and operations

### CS-36 — Order history [P1]

**Steps:** List and retrieve own orders and payment and shipping details.

**Expected:** Only owner sees own records; historical snapshots retained.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-37 — Order transitions [P0]

**Steps:** Attempt processing before payment, shipping after processing and delivery after shipping.

**Expected:** Only permitted transitions; history records actor, time and reason; delivered terminal in normal flow.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-38 — Shipping tracking [P1]

**Steps:** Admin records shipment and tracking; customer retrieves order.

**Expected:** Authorized update persists; owner sees tracking; other customers cannot access.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-39 — Paid cancellation [P0]

**Steps:** Request cancellation of paid order through administrator.

**Expected:** Manual review and external refund reference/approval required; no automatic refund.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-40 — Audit trail [P1]

**Steps:** Perform inventory, order and payment changes; inspect history.

**Expected:** Important operations traceable; sensitive secrets absent from logs.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-41 — Worker recovery [P0]

**Steps:** Restart worker during expiry or reconciliation; retry task.

**Expected:** Durable state permits safe retry without duplicate financial or stock effects.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-42 — API contract [P1]

**Steps:** Compare routes and schemas with OpenAPI; submit invalid requests.

**Expected:** Versioned API, documented errors and consistent responses; class-based views.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-43 — Database migrations [P0]

**Steps:** Apply migrations to empty PostgreSQL database and inspect constraints.

**Expected:** Migrations succeed; uniqueness, money and inventory constraints present.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

### CS-44 — Operational recovery [P1]

**Steps:** Review backup and restore procedure and perform authorized restore test.

**Expected:** Encrypted daily backups retained 30 days; monthly restore test; RPO 24h and RTO 8h targets.

**Evidence:** Relevant model/migration, service, API/permissions, database state and test results.

**Status:** NOT VERIFIED

## Design decisions and deployment dependencies

- Real SMS, payment gateway and production object storage providers are not selected; validate adapters and production configuration before release.
- Gateway-specific contract and transaction limits must be confirmed with the selected provider; do not invent provider behavior.
- Paid cancellation and exceptional late-payment handling require authorized manual review; automatic refunds are outside MVP.
- Confirm operational and legal requirements before launch, including tax treatment. Numeric performance targets are not yet specified.

## Recommended execution order

1. Map each scenario to source files, migrations and existing tests.
2. Run Django tests against PostgreSQL, then concurrency and financial integration tests.
3. Exercise full customer journey: registration, catalog, cart, checkout, payment, tracking.
4. Test background recovery, expiry, retries and administrative operations.
5. Review frontend separately; this checklist focuses on backend behavior.
6. Produce a gap report with status, evidence, severity and remediation.

## Audit record template

| Scenario | Status | Source evidence | Test command/result | Gap / next action |
|---|---|---|---|---|
| CS-XX | NOT VERIFIED | | | |

## Source references

- Business document sections 3, 8–10, 12–20 and 24 (use cases).
- Technical architecture document: Django/DRF, PostgreSQL, Celery/Redis, JWT, Docker and testing.
- Repository API documentation: `docs/API.md`.
