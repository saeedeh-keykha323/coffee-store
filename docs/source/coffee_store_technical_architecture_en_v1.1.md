# Coffee Online Store – Technical Architecture Document

**Version:** 1.1  
**Date:** 2026-12-13  
**Status:** Finalized implementation baseline; external provider credentials remain deployment dependencies

## 1. Purpose and Principles

The project is a single-vendor B2C online store. The architecture follows a decoupled Frontend and Backend approach: React provides the user interface, while Django manages all core business logic, data, authentication, and APIs.

Principles:
- Readability, simplicity, and testability take priority over unnecessary complexity.
- Business logic must not accumulate in Views.
- Development follows strict TDD from the very first implementation activity. Every feature begins with a failing automated test and follows Red-Green-Refactor.
- Financial integrity, security, and concurrency control are considered from the beginning.

## 2. Selected Technologies

| Area | Technology |
|---|---|
| Backend | Django |
| REST API | Django REST Framework |
| Frontend | React.js |
| Frontend Build Tool | Vite |
| Frontend Language | TypeScript |\n| Styling | Tailwind CSS |
| Database | PostgreSQL |
| Background Tasks | Celery |
| Broker and Cache | Redis |
| Authentication | JWT with Simple JWT |
| API Documentation | drf-spectacular and Swagger UI |
| Backend Testing | Django Test Framework / unittest |
| Frontend Testing | Vitest and React Testing Library |
| Python Environment | venv |
| Containerization | Docker and Docker Compose |
| Version Control | Git and GitHub |

React with Vite is suitable for the MVP because the Backend is independent and exposes a REST API, and there is currently no explicit SSR requirement. TypeScript is used for static typing and maintainability. Tailwind CSS is used for styling. The customer-facing interface must be Persian and RTL.

## 3. High-Level Architecture

```text
React + Vite
     |
     | HTTPS / REST API / JSON / JWT
     v
Django + Django REST Framework
     |
     +---------- PostgreSQL (primary data)
     |
     +---------- Redis (Broker / Cache)
                    |
                    v
                Celery Worker
                    ^
                    |
                Celery Beat
```

Frontend and Backend communicate through a versioned REST API using the `/api/v1/` prefix.

- React: Store pages, forms, and user interface.
- Django/DRF: Authentication, validation, permissions, business logic, and API.
- PostgreSQL: Primary and persistent data source.
- Redis: Celery message broker and, if needed, cache.
- Celery Worker: Executes background tasks.
- Celery Beat: Schedules periodic tasks, only when there is an actual need.

## 4. Django App Structure

| App | Responsibility |
|---|---|
| `accounts` | Users, registration, login, OTP, JWT, and addresses |
| `catalog` | Products, categories, and product variants |
| `cart` | Shopping cart and cart items |
| `inventory` | Stock, reservations, and stock release |
| `orders` | Orders, order items, and status lifecycle |
| `payments` | Payments, transactions, and gateway integration |
| `shipping` | Shipping costs and shipping information |

This division is based on business responsibilities; a separate App will not be created for every small model.

### Internal App Structure

Example structure for `catalog`:

```text
catalog/
├── migrations/
├── tests/
│   ├── __init__.py
│   ├── test_models.py
│   ├── test_services.py
│   ├── test_serializers.py
│   └── test_views.py
├── services/
│   ├── __init__.py
│   └── product_service.py
├── serializers/
│   ├── __init__.py
│   └── product_serializers.py
├── models.py
├── views.py
├── selectors.py
├── urls.py
├── permissions.py
├── admin.py
└── apps.py
```

Each App should have a structure appropriate to its actual size and requirements; empty or unnecessary folders and layers must not be created.

### Layer Responsibilities

- `models.py`: Models, relationships, and rules closely related to data.
- `serializers/`: Data transformation and validation of API input and output.
- `views.py`: Receiving requests, calling the appropriate layer, and constructing responses.
- `services/`: Business logic and operations that change business state.
- `selectors.py`: Complex or reusable read queries.
- `permissions.py`: Access control.
- `tests/`: Model, service, Serializer, View, and permission tests.

### View Policy

All API Views must be Class-Based Views; Function-Based Views are not allowed for APIs.

Permitted classes include:
- `APIView`
- `GenericAPIView`
- `ListAPIView`
- `RetrieveAPIView`
- `CreateAPIView`
- `ListCreateAPIView`
- `ModelViewSet`
- `GenericViewSet`

This requirement does not prohibit ordinary Python functions; functions are allowed in Services, Helpers, and Celery Tasks.

## 5. Frontend Architecture

```text
frontend/
├── public/
├── src/
│   ├── assets/
│   ├── components/
│   │   ├── common/
│   │   ├── layout/
│   │   └── product/
│   ├── pages/
│   │   ├── home/
│   │   ├── products/
│   │   ├── product-detail/
│   │   ├── auth/
│   │   ├── cart/
│   │   ├── checkout/
│   │   ├── orders/
│   │   └── admin/
│   ├── services/api/
│   ├── hooks/
│   ├── context/
│   ├── routes/
│   ├── utils/
│   ├── styles/
│   ├── App.jsx
│   └── main.jsx
├── tests/
├── package.json
└── vite.config.js
```

Suggested libraries:
- React for the user interface.
- React Router for routing.
- Axios for HTTP requests.
- TanStack Query for server data and request caching.
- Context API for simple global state.
- Tailwind CSS for styling.
- Vitest and React Testing Library for testing.

Redux is not required for the MVP.

Public pages include the home page, product listing and details, categories, and search. Customer pages include registration, login, password recovery, profile, addresses, cart, checkout, and orders. The MVP administration interface is Django Admin. A separate React administration dashboard is not included in the MVP. Administrative operations for products, categories, inventory, orders, payment records, and shipping configuration are performed through Django Admin.

## 6. Authentication and JWT

The recommended library is `djangorestframework-simplejwt`.

### Registration
1. The user submits a mobile number and password.
2. The Backend validates the input and creates the account in an unverified state.
3. An OTP is sent through Celery and the SMS provider.
4. The user submits the code.
5. The Backend verifies the code and confirms the mobile number.

### Login

Normal login uses a mobile number and password, not OTP. After successful validation, an Access Token and Refresh Token are issued.

### Token Policy
- The Access Token must have a short lifetime.
- The Refresh Token must be stored in an HttpOnly, Secure, host-only Cookie with `SameSite=Lax` in Production; its path must be restricted to authentication endpoints.
- The Access Token must be stored in React memory, not Local Storage.
- Refresh Token Rotation and Blacklisting must be enabled.
- Protected requests must use `Authorization: Bearer`.
- CSRF protection must be applied to Cookie-based requests.
- CORS, CSRF, and Cookie settings must be configured separately for development and Production environments.

### Final OTP Policy

| Item | Final Value |
|---|---:|
| Code length | 6 numeric digits |
| Code validity | 2 minutes |
| Maximum verification attempts | 5 |
| Resend cooldown | 60 seconds |
| Maximum issuance per mobile number | 5 per hour |
| Maximum issuance per IP | 10 per hour |
| Lock after 5 invalid attempts | 15 minutes |
| Storage | Secure hash only |
| Reuse | Single-use; prohibited |

OTP challenges must be purpose-bound (registration or password recovery). Issuing a new challenge invalidates the previous challenge for the same purpose. Generate codes using a cryptographically secure random generator. Never log OTP values. A failed SMS delivery must not verify or activate an account.

Registration and password recovery require a real SMS provider in Production. Until configured, these operations must return a controlled service-unavailable response. Development and automated tests may use a console/development adapter only.

## 7. Database and Data Integrity

PostgreSQL is the primary database.

- Define a Custom User Model before the first Migration.
- Use BIGINT for internal primary keys and Foreign Keys.
- Use UUID public identifiers only for User and Address. Other entities retain their approved identifier strategy; do not extend UUID use without explicit authorization.
- Use Unique Constraints and Check Constraints in the database.
- Add indexes based on actual queries.
- Store monetary values as integer Rial and use integer-safe arithmetic only. Floating-point monetary calculations are prohibited under this project policy.
- Manage Schema changes through Django Migrations.
- Store price snapshots and other important information in order items.

### Inventory and Order Concurrency Control

- Use `transaction.atomic()`.
- Use `select_for_update()` to lock the required records.
- Define appropriate Constraints.
- Test concurrent scenarios and prevent overselling.
- The standard inventory reservation window is exactly 15 minutes from successful checkout reservation.
- The normal payment deadline is 15 minutes from checkout.
- Expiration of the 15-minute timer alone does not authorize release when payment outcome is unknown.
- Unknown payment outcomes enter reconciliation; the inventory hold remains until a verified negative result or an authorized safe resolution.

## 8. Celery and Redis

Tasks suitable for Celery:
- Sending OTP messages.
- Sending order-status notifications only if an MVP channel is configured; order-status SMS is not required in the MVP.
- Sending email, if needed.
- Releasing expired reservations.
- Cleaning up temporary data.

Celery Beat should only be added for actual periodic tasks.

Rules:
- Core order and payment operations must first be recorded in the database.
- Tasks should be Idempotent wherever possible.
- Use patterns such as `transaction.on_commit()` to dispatch tasks after Commit.
- Handle task errors, retries, and logging.

## 9. Docker and Environments

Two independent Dockerfiles will be created:
- `Dockerfile.dev`: Development and testing.
- `Dockerfile.prod`: Production execution with the required dependencies and secure runtime configuration.

Structure:

```text
docker/
├── development/
│   └── entrypoint.sh
└── production/
    └── entrypoint.sh

Dockerfile.dev
Dockerfile.prod
compose.yaml
```

Suggested Compose services:

| Service | Purpose |
|---|---|
| `backend` | Run Django |
| `frontend` | Run React in development |
| `db` | PostgreSQL |
| `redis` | Redis |
| `celery_worker` | Execute tasks |
| `celery_beat` | Schedule tasks, if needed |

In Production, the Frontend is served as static files after Build; the Vite Development Server must not run in Production. Nginx or an appropriate web service may serve Frontend files and manage the Reverse Proxy.

Local source code must not be mounted as a Bind Mount into the Production Image, and containers should run as a non-root user wherever possible.

### Python Virtual Environment

Use `.venv` for local development. In Docker, dependencies are installed inside the Image; the local `.venv` is not included in the Image. These two approaches complement each other.

## 10. Testing and TDD

**TDD is mandatory from the very first implementation activity. It must not be postponed until after features or application code have been implemented.**

Before implementing application functionality, establish and verify Backend and Frontend test runners, database test isolation, test data factories, and coverage reporting. The infrastructure setup itself must be verified before feature development begins.

For every feature, component, service, API endpoint, business rule, and integration, follow this exact cycle:

1. **RED:** Write the relevant automated test before the implementation and run it. Confirm that it fails for the expected reason.
2. **GREEN:** Implement the minimum code required to pass the test and run it again.
3. **REFACTOR:** Improve the implementation while keeping tests green; rerun relevant tests.

Do not implement functionality first and add tests afterward. Do not skip, weaken, disable, or delete tests to obtain a passing suite. Never report a test as passed unless it was actually executed. Include unit, integration, API, permission, validation, security, transaction, concurrency, and end-to-end tests where applicable. Use development-only fakes for external providers and test that they cannot be enabled in Production.

Backend testing uses the Django Test Framework and the unittest style. `django.test.TestCase` is the default choice for tests that require Django features and a test database.

Test types:
- Model Tests
- Service Tests
- Serializer Tests
- API/View Tests
- Permission Tests
- Integration Tests
- Celery Task Tests

TDD cycle:
1. **Red:** Write a test that describes the expected behavior and initially fails.
2. **Green:** Write the minimum code required to make the test pass.
3. **Refactor:** Improve the structure without changing behavior while keeping the tests green.

Run tests:

```bash
python manage.py test
```

In Docker:

```bash
docker compose exec backend python manage.py test
```

Tests must cover real behavior. Critical tests include authentication, permissions, inventory, order creation, duplicate payments, and order ownership. The Frontend is tested with Vitest and React Testing Library.

## 11. API Documentation

Use `drf-spectacular` to generate the OpenAPI Schema.

Suggested paths:

```text
/api/schema/
/api/docs/
/api/redoc/
```

Endpoint inputs, outputs, errors, and permissions must be documented. Access to documentation may be restricted or disabled in Production.

## 12. Final Repository Structure

```text
coffee-store/
├── backend/
│   ├── config/
│   │   ├── settings/
│   │   │   ├── base.py
│   │   │   ├── development.py
│   │   │   └── production.py
│   │   ├── urls.py
│   │   ├── celery.py
│   │   └── wsgi.py
│   ├── apps/
│   │   ├── accounts/
│   │   ├── catalog/
│   │   ├── cart/
│   │   ├── inventory/
│   │   ├── orders/
│   │   ├── payments/
│   │   └── shipping/
│   ├── common/
│   │   ├── exceptions/
│   │   ├── pagination/
│   │   ├── permissions/
│   │   └── utils/
│   ├── requirements/
│   │   ├── base.txt
│   │   ├── development.txt
│   │   └── production.txt
│   ├── tests/
│   └── manage.py
├── frontend/
│   ├── public/
│   ├── src/
│   ├── tests/
│   ├── package.json
│   └── vite.config.js
├── docker/
│   ├── development/
│   └── production/
├── docs/
│   ├── architecture/
│   ├── api/
│   └── database/
├── Dockerfile.dev
├── Dockerfile.prod
├── compose.yaml
├── .env.example
├── .gitignore
└── README.md
```

## 13. Git and GitHub

Branches:
- `main`: Stable version.
- `feature/...`: Feature development.
- `fix/...`: Bug fixes.
- `refactor/...`: Refactoring.

Commit examples:

```text
feat: add user registration
test: add registration service tests
fix: prevent duplicate cart items
refactor: improve product selectors
docs: update API documentation
```

Real `.env` files, `.venv`, `node_modules`, cache files, and secrets must not be committed to Git. The `.env.example` file must be kept in the Repository without real secrets.

## 14. Confirmed Business Decisions

1. The business model is single-vendor B2C.
2. Product browsing is public; purchasing requires an account.
3. Registration uses a mobile number and password, and the number is verified through OTP.
4. Normal login uses a mobile number and password.
5. Password recovery uses SMS OTP.
6. The customer's cart is stored in the database and remains available after logout.
7. Guest carts are not enabled in the MVP.
8. The current price is checked before order creation; the price recorded in an order remains fixed.
9. Shipping cost is fixed and configurable by the administrator in the MVP.
10. Discounts and campaigns are outside the MVP scope.
11. Online payment is implemented through an independent payment-gateway integration layer.
12. Inventory reservation and expiration of unpaid orders are included.
13. In the first version, order cancellation is handled by contacting the administrator.
14. Returns and automatic refunds are outside the MVP scope.
15. The user interface is Persian and the displayed currency is Toman.
16. Tax is not calculated separately in the MVP; legal requirements must be reviewed before the actual launch.
17. The administrator manages products, orders, and inventory; there is no separate warehouse-staff role.

## 15. Project Implementation Sequence

| Stage | Title | Deliverable |
|---:|---|---|
| 1 | Repository Setup | Git, GitHub, and initial structure |
| 2 | Python Environment Setup | venv and dependencies |
| 3 | Django Setup | Project configuration and structure |
| 4 | Docker and PostgreSQL | Containerized development environment |
| 5 | Custom User Model | Main user model |
| 6 | Authentication | Registration, OTP, login, and JWT |
| 7 | DRF and Swagger | API infrastructure and documentation |
| 8 | Catalog | Products, categories, and variants |
| 9 | Cart | Shopping cart |
| 10 | Inventory | Stock and reservations |
| 11 | Orders | Order creation and status lifecycle |
| 12 | Payments | Payment and transaction verification |
| 13 | Celery and Redis | SMS and background tasks |
| 14 | Shipping | Address and shipping |
| 15 | Admin | Administrative operations |
| 16 | Frontend | React implementation |
| 17 | Docker Production | Deployment preparation |
| 18 | Final Review | Testing, security, documentation, and bug fixing |

TDD is mandatory from the first implementation activity and continues feature by feature. Docker and test infrastructure must also be established early. The project sequence is an implementation dependency guide, not permission to write production functionality before its tests.

## 16. Finalized Implementation Decisions and External Dependencies

The following decisions are final for the MVP and must not be reopened during implementation.

### 16.1 SMS and Payment Provider Selection

No SMS provider or payment gateway has been selected. This is intentional and is not permission to invent a provider.

- Implement provider-independent interfaces and adapters.
- Implement development/test-only fake or console adapters.
- Never enable fake or console adapters in Production.
- Production SMS-dependent OTP operations remain unavailable until a real SMS provider and credentials are configured.
- Real payment checkout remains unavailable until a real gateway adapter, credentials, callback configuration, and server-side verification are configured.
- Missing provider credentials must not block implementation or tests of unrelated functionality.
- Do not claim real payment or SMS functionality is operational before an actual integration is configured and verified.

### 16.2 Payment and Reconciliation

Payment operations must support initiation, callback handling, server-side verification, transaction lookup, and reconciliation. Browser redirects are not proof of payment.

- Maximum payment attempts per order within the normal payment window: 3.
- A verified success commits the reservation as a sale.
- A verified failure may release the reservation.
- An unknown outcome enters `Reconciliation Required`; it must never be treated as failure.
- Reconciliation attempts occur immediately, then after 1, 5, and 15 minutes, and every 30 minutes thereafter up to 24 hours.
- After 24 hours, unresolved cases are escalated to an administrator. This is an escalation threshold, not an automatic inventory-release deadline.
- Inventory remains held while payment is unresolved. Release requires a verified negative result or an authorized resolution establishing that release is safe.
- Late successful payments must be recorded idempotently. If fulfillment is no longer possible, create an operational exception for administrator resolution; automatic refunds are out of MVP scope.

### 16.3 Reservation and Order Expiration

- The standard inventory reservation window is exactly 15 minutes from successful checkout reservation.
- The normal payment deadline is 15 minutes from checkout.
- The standard reservation timer and the exceptional hold for an unknown payment outcome are distinct concepts.
- The 15-minute timer alone must never release stock while payment status is unknown.
- An unpaid order may become `Expired` only after the payment attempts have verified terminal non-success outcomes and safe inventory release is established.

### 16.4 Order and Payment State

Order and Payment Attempt states are independent.

Order states: `Pending Payment`, `Processing`, `Shipped`, `Delivered`, `Expired`, `Cancelled`.

Payment Attempt states: `Created`, `Initiation Pending`, `Awaiting Customer`, `Verification Pending`, `Succeeded`, `Failed`, `Expired`, `Reconciliation Required`.

Every state transition must be validated and audited. Duplicate callbacks and requests must be idempotent. Expired and Cancelled orders are not automatically reactivated.

### 16.5 Financial Policy

- Store all authoritative monetary amounts as integer Rial.
- Display customer-facing prices in Toman.
- 1 Toman = 10 Rial.
- All valid amounts must be multiples of 10 Rial; reject invalid values rather than silently rounding.
- Use integer arithmetic only; never use floating-point calculations for money.
- Snapshot item prices and shipping cost when the order is created.
- No separate tax calculation, discounts, coupons, or campaigns in the MVP.
- Review applicable tax and legal obligations before actual launch.
- A payment adapter converts units only according to the selected provider's official contract.

### 16.6 Cart, Address, and Shipping

- Guest cart and Guest Checkout are excluded. Only authenticated customers may use a cart or checkout.
- Cart contents persist after logout; adding to cart does not reserve stock.
- Maximum quantity per variant in a cart: 10.
- Iranian mobile numbers are normalized to canonical international format with ASCII digits.
- Address fields: recipient full name and mobile, province, city, 10-digit postal code, full address, building number, optional unit, and optional delivery note.
- Order address is snapshotted at order creation.
- MVP shipping geography is nationwide Iran, with one fixed administrator-configurable fee, no regional differentiation, no free-shipping threshold, and no carrier integration.
- Checkout is disabled until a valid shipping fee is configured. Existing orders are not changed when the fee changes.

### 16.7 Product, Variant, Media, and Administration

- Inventory belongs to ProductVariant.
- Use structured product fields, not a generalized dynamic attribute engine.
- Coffee-specific attributes may include origin, region, processing method, roast level, species, and tasting notes.
- Variant includes unique SKU, price, weight/size, applicable grind or packaging option, and inventory relationship.
- Development media uses local storage on a Docker volume.
- Production media uses configurable S3-compatible object storage.
- Maximum image size: 5 MB; allowed formats: JPEG, PNG, WebP; validate actual file type.
- Django Admin is the MVP administration interface. A separate React admin dashboard is out of MVP scope.
- No separate warehouse-staff role.
- Financial, order, and stock movement records must not be physically deleted through ordinary administration operations. Manual stock changes require a reason and audit record.

### 16.8 API and Identifiers

- Default page size: 20; maximum: 100.
- Use a consistent API error structure.
- Checkout requires an idempotency key.
- Payment initiation and callbacks must be idempotent.
- Public order numbers must be unique, non-sequential, and use a recognizable project prefix.
- UUID public identifiers are approved only for User and Address.
- Do not expose sequential internal database IDs as public order identifiers.

### 16.9 Authentication and Password Security

- Access Token lifetime: 15 minutes.
- Refresh Token lifetime: 7 days.
- Refresh rotation and blacklist/revocation are enabled.
- Access Token is stored in React memory only.
- Refresh Token is stored in an HttpOnly, Secure, host-only Cookie in Production, with `SameSite=Lax` and a restricted authentication path.
- Cookie-based refresh and logout require CSRF protection.
- Minimum password length: 10 characters; use Django password hashing and validators, including common-password validation.
- Apply rate limiting to repeated failed login attempts.
- Password recovery responses must not reveal whether a mobile number exists.

### 16.10 Logging, Backup, and Deployment

- Operational log retention: at least 30 days.
- Business audit retention: at least one year.
- Encrypted daily backups retained for 30 days.
- Perform and document a restoration test at least monthly.
- Target RPO: 24 hours; target RTO: 8 hours.
- Never log passwords, OTP values, access/refresh tokens, or provider secrets.
- PostgreSQL is authoritative for business, payment, and inventory data; Redis is not an authoritative store.
- Production requires HTTPS, configured domain/origin, real secrets, and real provider configuration where the relevant feature is enabled.
- Do not claim full Production readiness while required external dependencies remain unconfigured.

### 16.11 Implementation Authorization

The current implementation mission explicitly authorizes building the complete project from scratch. Any earlier statement in the reference documents that prohibits implementation or requires repeated stage-by-stage authorization is superseded by this authorization. All other approved requirements and architecture decisions remain valid.

Do not reopen finalized decisions, request repeated approvals, or generate another decision register. If an actual contradiction, security issue, or implementation blocker is discovered, document the evidence and resolve it without silently inventing business policy.

## Summary

The project's baseline architecture consists of **React + Vite + TypeScript + Tailwind CSS** for the Frontend and **Django + DRF** for the Backend, with **PostgreSQL** as the primary database, **Celery + Redis** for background tasks, **JWT** for authentication, **drf-spectacular** for API documentation, **unittest and strict TDD from the first implementation activity** for testing, and **Docker** for development and Production environments.

The goal is to build a modular, readable, testable, and extensible system without adding complexity that provides no practical value within the current project scope.
