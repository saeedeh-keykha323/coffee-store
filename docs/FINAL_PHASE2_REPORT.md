# Coffee Store — Phase 2 Audit and Corrective Implementation Report

**Assessment:** Partially verified; not yet delivery-ready for production.

This phase continued the existing repository. It did not recreate the project. The approved v1.1 analysis and technical architecture documents remain under `docs/source/` and remain authoritative.

## 1. Repository baseline retained

- Seven Django domain apps: `accounts`, `catalog`, `cart`, `inventory`, `orders`, `payments`, and `shipping`.
- React + TypeScript + Vite frontend retained.
- PostgreSQL, Redis/Celery, Docker Compose, Nginx, Django Admin, API configuration, source reference documents, and existing tests retained.
- 22 Django migration files across the seven apps.

## 2. Corrective implementation completed in this phase

### Authentication and accounts

- Added PostgreSQL transaction-scoped advisory locks for OTP issuance by mobile/purpose and source IP.
- OTP remains purpose-bound and HMAC-SHA256 hashed; it has an exact two-minute lifetime from the recorded challenge creation time, five verification attempts, a 60-second resend cooldown, five issuances per mobile per hour, ten per IP per hour, and a 15-minute lockout measured from the fifth invalid attempt.
- Added `locked_until` and a data migration to backfill existing lockout windows.
- OTP delivery task messages expire after 120 seconds; workers refuse to send expired challenges. Redis persistence is disabled so short-lived OTP payloads are not written to Redis AOF/RDB files.
- Registration remains inactive until OTP verification. Login remains password-only. Password recovery consumes a one-time hashed grant and blacklists outstanding refresh tokens.
- Refresh handling now uses the public user UUID, rotates/blacklists refresh tokens, applies a refresh throttle, and distinguishes invalid tokens from unexpected database errors.
- Frontend API client now performs CSRF bootstrap, keeps access JWT in memory, shares one refresh request across concurrent 401s, and notifies the auth context when refresh fails.

### Inventory, checkout, orders, and payments

- Reservation creation now uses one timestamp for `created_at` and `expires_at`, making the standard reservation window exactly 15 minutes. A migration aligns existing reservation expiries.
- Added database constraints for reservation quantity, non-zero stock movements, and order-item quantity.
- Checkout now stores a SHA-256 request fingerprint covering cart lines, old/current prices, shipping fee, address snapshot, and price-confirmation data. Same-key/different-payload reuse is rejected; stale cart or shipping summaries are rejected.
- Stock reservation, commitment, release, and adjustment continue to use transactions and row locks; release/commit validate the reservation ledger against order items and stock counters.
- Payment initiation persists the attempt before network I/O. Unknown outcomes are retained for reconciliation and do not release stock. Payment attempts have an append-only transition history and a unique non-empty gateway reference.
- Gateway callbacks map by gateway reference, require adapter-level callback authentication, and verify server-to-server using the stored attempt amount. The default/disabled adapter fails closed.
- Added safe payment retry UI on order details; retry is available only after a terminal negative attempt and before the payment deadline. The payment-result page ignores redirect query status and fetches the customer's order state from the API; idempotency context is retained while an order remains unresolved.
- Added owner checks to the development payment simulator.
- Admin-only stock adjustment, paid-order cancellation, and payment-exception resolution now check model permissions and surface domain errors rather than exposing unhandled errors.

### Shipping, money, and frontend

- Postal-code validation now normalizes Persian/Arabic digits before enforcing ten digits.
- Product listing excludes products whose category is inactive.
- Checkout summary now exposes a cart/shipping fingerprint; the frontend persists it for same-tab idempotent retries and rotates checkout keys when a refreshed cart fingerprint changes.
- Added loading/error/empty states to account, address, orders, and checkout pages.
- Added React Testing Library tests for login, registration/OTP, checkout, payment retry, server-authoritative payment-result handling, and API-client refresh behavior. These tests are authored but not executed in this environment.

### Configuration, operations, and documentation

- Production settings fail closed on placeholder secrets, default database passwords, wildcard origins, non-HTTPS frontend origins, placeholder storage buckets, and development/fake SMS/payment adapters (including adapter class paths).
- Production S3 configuration validates bucket/region and paired access-key credentials; HTTPS is required for custom S3 endpoints.
- Redis persistence is disabled in development and production Compose configurations.
- Added age-encrypted PostgreSQL backup/restore scripts and a 30-day local encrypted-backup rotation; host scheduling, off-host storage, key custody, and actual restore drills remain operator tasks.
- Added/updated the requirement traceability matrix, schema notes, API contract notes, verification record, backup runbook, and this report.

## 3. Requirement traceability

The detailed matrix is [`audit/requirement-traceability-matrix.md`](audit/requirement-traceability-matrix.md). It records the requirement, app/component, source files, status, gaps, corrective action, and verification method. Statuses are conservative: a source file or class is not treated as proof of runtime behavior.

## 4. Verification results

### Executed successfully

- `python -m compileall -q backend` — passed.
- Pure Python tests: `test_business_rules.py`, `test_financial_rules.py`, and `test_mobile_normalization.py` — **10 passed**.
- YAML parsing for `compose.yaml` and `compose.prod.yaml` — passed; six services in each file.
- `bash -n` for both Docker entrypoints and both PostgreSQL backup/restore scripts — passed.
- TypeScript syntax transpilation for seven frontend source/test files — passed. This is syntax parsing, not a type-check or bundle build.
- Static migration dependency scan — **23 migration files** found; all local-app dependency references resolve. This is not a substitute for Django's migration loader.

### Not executed / blocked

- Full Django/DRF tests, new API/model/payment/auth tests, and PostgreSQL `TransactionTestCase` concurrency tests — Django is not installed; full pytest collection previously stopped with `ModuleNotFoundError: django`.
- Django migration loader, `makemigrations --check`, model system checks, and PostgreSQL schema/constraint validation — blocked by missing Django/runtime database.
- Vitest/React Testing Library tests — authored, but `node_modules` is absent and `vitest` is not installed.
- Full TypeScript type-check and Vite production build — blocked by absent React, React Router, Axios, Vite and JSX type dependencies. The initial missing API export found during type-check inspection was corrected; remaining diagnostics are dependency-related and cannot establish a clean type-check.
- Docker image builds, Compose runtime, migrations in a real database, Celery worker/beat, Nginx routing, S3 uploads, and production startup — Docker executable is unavailable.
- Real SMS delivery, payment gateway initiation/verification/callback authentication, and S3 storage — intentionally unconfigured external providers; no credentials or fake production providers were added.
- Backup execution and restore drill — scripts were syntax-checked only; Docker and production credentials are unavailable.

### Environment investigation

- Python 3.13.5 and Node 22.16.0 are available.
- Django/DRF/Celery wheels were not present in the pip or uv caches; no alternate preinstalled Django environment was found.
- A direct Django wheel download probe failed because package-index DNS/network resolution was unavailable.
- Global Node packages include TypeScript but not React, Axios, Vite, Vitest, or the project's frontend dependencies.
- Docker is not installed/available in the execution environment.

## 5. Remaining issues before production release

1. Install the pinned backend/frontend dependencies in a network-enabled environment; run the complete Django and Vitest suites and fix any runtime/type failures.
2. Run `manage.py check`, `makemigrations --check`, apply all migrations to a clean PostgreSQL database, and verify constraints and migration ordering with Django itself.
3. Execute PostgreSQL concurrency tests for overselling, same-key checkout, and overlapping reconciliation workers; review lock behavior under real database contention.
4. Select and implement a real SMS provider and payment gateway. The payment adapter must implement callback signature authentication, initiation, server-side verification, and transaction lookup. Keep both providers disabled until verified.
5. Configure a real S3-compatible bucket and credentials/instance role; verify image upload, retrieval, permissions, and size/content validation.
6. Configure the production TLS terminator and trusted client-IP forwarding. The included Nginx config assumes it receives the true client address; if another proxy sits in front, configure its trusted real-IP chain rather than trusting arbitrary forwarded headers.
7. Schedule daily encrypted backups to off-host storage, protect the age identity, and complete a monthly restore drill. Add production monitoring and log-retention policies.
8. Generate and commit a frontend lockfile in a network-enabled environment so frontend dependency resolution is reproducible.

## 6. Exact setup instructions

### Development with Docker Compose

From the repository root:

```bash
cp .env.example .env
# Edit .env if local ports, passwords, or provider adapters differ.
docker compose up --build
```

The development Compose stack starts PostgreSQL, Redis, Django, Celery worker/beat, and the Vite frontend. Open the frontend at `http://localhost:5173`; the Django API is exposed at `http://localhost:8000/api/v1/` and Django Admin at `http://localhost:8000/admin/`.

Create the first admin user:

```bash
docker compose exec backend python manage.py createsuperuser
```

The development settings use the console SMS adapter and fake payment adapter only when `DEBUG=True`. The fake payment route and endpoint are not included in production URL configuration.

### Development without Docker

Prerequisites: Python 3.13-compatible PostgreSQL and Redis services, and Node.js 22/npm.

Load the root `.env` into the current shell first; Compose loads it automatically, but a manually launched Django process does not. On Windows PowerShell:

```powershell
Get-Content .env | Where-Object { $_ -match '^[A-Za-z_][A-Za-z0-9_]*=' } | ForEach-Object {
  $name, $value = $_.Split('=', 2)
  Set-Item -Path "Env:$name" -Value $value
}
$env:POSTGRES_HOST = 'localhost'
$env:REDIS_URL = 'redis://localhost:6379/0'
```

On macOS/Linux:

```bash
set -a; source .env; set +a
export POSTGRES_HOST=localhost REDIS_URL=redis://localhost:6379/0
```

Backend:

```bash
cd backend
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements/development.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 0.0.0.0:8000
```

Run the Celery worker and scheduler in separate backend terminals:

```bash
celery -A config worker -l info
celery -A config beat -l info
```

Frontend, in another terminal:

```bash
cd frontend
npm install
npm run dev
```

Keep the same environment loaded in the worker/beat terminals and the frontend terminal. No real SMS/payment provider is configured by default.

### Production Compose (not a public-launch approval)

```bash
cp .env.production.example .env.production
# Replace every placeholder, configure domain/origins, database secret,
# S3 bucket/region and instance-role or paired S3 credentials.
# Keep SMS_ADAPTER=disabled and PAYMENT_ADAPTER=disabled until real adapters are implemented.
docker compose -f compose.prod.yaml --env-file .env.production up --build -d
```

The production web container exposes HTTP port 80 and must sit behind a correctly configured TLS terminator. Production startup, migrations, provider integration, storage, backup/restore, and security controls have not been runtime-verified here.

## 7. Final status

The repository is materially more complete than the initial implementation foundation, and the corrective work plus tests/documentation are present. However, because the Django runtime, frontend dependencies, PostgreSQL, Docker, real providers, and production infrastructure could not be exercised, the correct status is **partially verified — not production-ready**. No claim of end-to-end runtime success is made.
