# API Endpoint Inventory

All API paths below are relative to `/api/v1/` unless noted. The API is implemented with Django REST Framework. Authentication uses a short-lived Bearer access JWT and an HttpOnly refresh cookie. URL registrations are owned by the seven domain apps and composed by `config/urls.py`; all API views are class-based.

## Public catalog and store information

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/api/v1/categories/` | Public | Active category list |
| GET | `/api/v1/categories/{slug}/` | Public | Category detail |
| GET | `/api/v1/products/` | Public | Active product list; search, category, price-range, featured and ordering filters |
| GET | `/api/v1/products/{slug}/` | Public | Product detail with variants and images |
| GET | `/api/v1/store/contact/` | Public | Store contact information |
| GET | `/api/health/` | Public | Database-backed health check |

## Authentication and accounts

| Method | Path | Access | Purpose |
|---|---|---|---|
| POST | `/api/v1/auth/register/` | Public | Start mobile/password registration and issue registration OTP |
| POST | `/api/v1/auth/otp/verify/` | Public + CSRF | Verify registration OTP; activate account and issue JWTs |
| POST | `/api/v1/auth/login/` | Public + CSRF | Mobile/password login; OTP is not used for normal login |
| GET | `/api/v1/auth/csrf/` | Public | Initialize/read CSRF token for cookie-authenticated requests |
| POST | `/api/v1/auth/refresh/` | Refresh cookie + CSRF | Rotate refresh token and return a new access token |
| POST | `/api/v1/auth/logout/` | Authenticated + CSRF | Blacklist refresh token and clear cookie |
| GET | `/api/v1/auth/me/` | Authenticated | Current account profile |
| PATCH | `/api/v1/auth/me/` | Authenticated | Update permitted profile fields |
| POST | `/api/v1/auth/password-recovery/` | Public | Start password recovery with SMS OTP |
| POST | `/api/v1/auth/password-recovery/verify/` | Public | Verify recovery OTP and issue short-lived recovery grant |
| POST | `/api/v1/auth/password-recovery/complete/` | Public + recovery grant | Set new password, consume grant and revoke outstanding refresh tokens |
| GET/POST | `/api/v1/addresses/` | Authenticated | List/create current customer's addresses |
| GET/PATCH/DELETE | `/api/v1/addresses/{public_id}/` | Authenticated owner | Retrieve/update/delete an owned address |

## Cart and checkout

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/api/v1/cart/` | Authenticated | Current customer's cart and current prices |
| POST | `/api/v1/cart/` | Authenticated | Add a product variant and quantity |
| PATCH | `/api/v1/cart/` | Authenticated | Update an owned cart item quantity |
| DELETE | `/api/v1/cart/` | Authenticated | Remove an owned cart item |
| GET | `/api/v1/checkout/summary/` | Authenticated | Current cart, SHA-256 cart/shipping fingerprint, price changes, shipping configuration and total preview |
| POST | `/api/v1/checkout/` | Active, phone-verified customer | Create order using address public UUID, required `cart_fingerprint`, price-confirmation data and `Idempotency-Key` header |

## Orders and payments

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/api/v1/orders/` | Authenticated owner | Paginated order history |
| GET | `/api/v1/orders/{order_number}/` | Authenticated owner | Order snapshot, payment attempts and shipment data |
| POST | `/api/v1/payments/initiate/` | Authenticated order owner | Initiate payment using `Idempotency-Key` header |
| POST | `/api/v1/payments/callback/` | Gateway callback | Requires `reference` and `event_id`; maps through the unique gateway reference, requires the selected adapter's callback-signature authentication, then verifies server-to-server using the stored attempt amount. With no real provider adapter configured, callbacks fail closed. |
| POST | `/api/v1/payments/dev-complete/` | Authenticated; DEBUG only | Development payment simulator; route is not registered in production |

## Administration

There is no React admin API or separate admin dashboard. Product, category, variant, stock, shipping fee, order, shipment and payment exception administration is performed through Django Admin at `/admin/`. Privileged stock/order/payment workflows call domain services rather than directly editing audit-sensitive state.

## Error and idempotency notes

- Validation errors use the shared `error` envelope.
- Checkout requires a non-empty idempotency key and the validated `cart_fingerprint` is passed from the API view to the service; the same customer/key and identical request fingerprint returns the existing order; reusing the key with a different cart, shipping fee, address snapshot or price confirmation returns a conflict.
- Payment initiation uses a global unique idempotency key; repeated requests return the existing attempt and its stored redirect URL where available.
- Callback event identifiers are unique; callbacks are mapped through the unique gateway reference and duplicate event payloads are idempotent while identifier/payload collisions are rejected.
- Browser redirect query parameters are not proof of payment; only server-side verification changes payment state.

> The endpoint inventory is based on URL configuration and view source. Full API schema generation and endpoint runtime tests remain unexecuted in this environment.
