# Coffee Store — MVP Implementation

Persian (RTL) single-vendor coffee and accessories storefront. The repository follows the supplied Business Analysis Guide v1.1 and Technical Architecture v1.1 as its implementation baseline.

> **Verification status:** This repository contains a substantial implementation baseline, but it is **not yet a verified production-ready delivery**. The execution environment had no network access, Django/Node dependencies could not be installed, Docker was unavailable, and PostgreSQL migrations/integration tests could not be generated or run here. See [`docs/audit/requirement-traceability-matrix.md`](docs/audit/requirement-traceability-matrix.md) and [`docs/operations/VERIFICATION.md`](docs/operations/VERIFICATION.md) for audit status and exact verification evidence. Do not deploy this build to production without completing those checks.

## Stack

- Backend: Python 3.13, Django 5.2, Django REST Framework, SimpleJWT, drf-spectacular
- Frontend: React 19, TypeScript, Vite, Tailwind CSS 4, React Router, TanStack Query, Axios
- Data/infrastructure: PostgreSQL 17, Redis 7, Celery worker + Beat
- Tests: Python `unittest` / Django TestCase, Vitest + React Testing Library
- Deployment: Docker Compose; separate development and production images

## Repository map

```text
coffee-store/
├── backend/
│   ├── config/                 # Django settings, URL routing, Celery
│   ├── apps/accounts/          # Custom user, addresses, OTP, JWT
│   ├── apps/catalog/           # Categories, products, variants, images
│   ├── apps/cart/              # Persistent authenticated carts
│   ├── apps/inventory/         # Stock, reservations, stock movements, expiry task
│   ├── apps/orders/            # Checkout, order snapshots, status history
│   ├── apps/payments/          # Attempts, gateway contract, callback, reconciliation
│   ├── apps/shipping/          # Fixed shipping fee and shipment/tracking data
│   ├── common/                 # Money helpers, pagination, API errors
│   └── requirements/           # Pinned Python dependencies
├── frontend/src/
│   ├── pages/                  # Domain-oriented customer pages
│   ├── routes/                 # Central React route composition
│   ├── services/api/           # Shared transport + domain API clients
│   ├── context/                # In-memory access-token/auth context
│   └── styles/                 # Persian RTL styling
├── docker/                     # Development/production entrypoints and Nginx
├── docs/                       # Architecture, API, database, test and delivery reports
├── scripts/                    # Operational scripts
├── Dockerfile.dev
├── Dockerfile.prod
├── Dockerfile.frontend.prod
├── compose.yaml
└── compose.prod.yaml
```

## Prerequisites

- Docker Desktop (Windows/macOS) or Docker Engine + Compose plugin (Linux)
- Git (optional)
- For running without Docker: Python 3.13+, PostgreSQL 17+, Redis 7+, Node.js 22+, npm 10+

## Development setup (Docker)

Run all commands from the repository root (`coffee-store/`).

1. Copy the environment template:

   **PowerShell**
   ```powershell
   Copy-Item .env.example .env
   ```

   **macOS/Linux**
   ```bash
   cp .env.example .env
   ```

2. Edit `.env`. For local development the sample `SMS_ADAPTER=console` and `PAYMENT_ADAPTER=fake` are development-only. Change the Django secret to a random value. The development-only registration/recovery API response may include `development_otp` while `DEBUG=True`; the adapter does not log OTP values. Never expose this mode in production.

3. Build and start services:
   ```bash
   docker compose up --build
   ```

4. Create an administrator in a second terminal, from the repository root:
   ```bash
   docker compose exec backend python manage.py createsuperuser
   ```
   Enter an Iranian mobile number and a strong password. The custom user manager marks a superuser's phone as verified.

5. Open:
   - Store: http://localhost:5173
   - API health: http://localhost:8000/api/health/
   - Swagger: http://localhost:8000/api/docs/
   - OpenAPI schema: http://localhost:8000/api/schema/
   - Django Admin: http://localhost:8000/admin/

6. In Django Admin, create categories, products, variants, and stock (stock rows are created when variants are created). Set the fixed shipping fee in **Shipping configurations** and set `is_configured=True`. Until then checkout intentionally returns a conflict.

### Development commands

```bash
# Backend tests (inside backend container)
docker compose exec backend python manage.py test

# Backend syntax compilation
docker compose exec backend python -m compileall -q .

# Frontend typecheck and tests
docker compose exec frontend npm run typecheck
docker compose exec frontend npm test

# Frontend production build
docker compose exec frontend npm run build

# Migrations are applied by the development entrypoint.
# Generate a migration only after an intentional model change:
docker compose exec backend python manage.py makemigrations
# Apply existing migrations explicitly:
docker compose exec backend python manage.py migrate

# Stop services; keep database volumes
docker compose down

# Destructively remove local database/cache/media volumes
docker compose down -v
```

## Local setup without Docker

Run three terminals from the repository root.

### Terminal 1 — PostgreSQL and Redis

Start PostgreSQL and Redis locally, create a database/user matching `.env`, and set `POSTGRES_HOST=127.0.0.1`, `REDIS_URL=redis://127.0.0.1:6379/0`.

### Terminal 2 — Backend

```bash
cd backend
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements/development.txt
# Set DJANGO_SETTINGS_MODULE=config.settings.development and database/SMS/Redis env vars.
python manage.py migrate
# Only after an intentional model change: python manage.py makemigrations
python manage.py createsuperuser
python manage.py runserver
```

### Terminal 3 — Celery and frontend

```bash
cd backend
# activate the same venv first
celery -A config worker -l info
```

In a fourth terminal, run Beat (periodic reservation expiry and payment reconciliation):

```bash
cd backend
# activate the same venv first
celery -A config beat -l info
```

In another terminal:

```bash
cd frontend
npm install
npm run dev
```

## Configuration variables

See `.env.example`. Key settings:

| Variable | Purpose |
|---|---|
| `DJANGO_SECRET_KEY` | Django signing secret; unique random production value |
| `DEBUG` | Development-only debug flag |
| `ALLOWED_HOSTS` | Explicit host allowlist |
| `POSTGRES_*` | PostgreSQL connection |
| `REDIS_URL` | Celery broker/result backend |
| `CORS_ALLOWED_ORIGINS` | Explicit frontend origins; never wildcard with credentials |
| `CSRF_TRUSTED_ORIGINS` | Trusted browser origins |
| `SMS_ADAPTER` | `console` only in development, `disabled` until production provider configured |
| `SMS_ADAPTER_CLASS` | Optional Python dotted path to a real SMS adapter implementing `send(mobile, code)` |
| `PAYMENT_ADAPTER` | `fake` only in development, `disabled` until a real gateway exists |
| `PAYMENT_GATEWAY_ADAPTER_CLASS` | Optional dotted path to a real gateway adapter implementing initiation, verification and lookup contracts |
| `AWS_STORAGE_BUCKET_NAME` | Required production S3-compatible media bucket |
| `AWS_S3_ENDPOINT_URL` | Optional S3-compatible endpoint |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | Production object-storage credentials |

## Business rules implemented in code

- All authoritative money is integer Rial; displayed values use integer Toman (`1 Toman = 10 Rial`). Invalid amounts not divisible by 10 Rial are rejected in checkout/shipping validation.
- Authenticated, active, phone-verified customers only can checkout. Guest cart is excluded.
- Cart quantity is capped at 10 per variant; adding to cart does not reserve stock.
- Checkout snapshots item prices, address and shipping fee; the idempotency fingerprint covers cart lines/prices, shipping fee, address snapshot and price-confirmation payload. Reusing a key with a different payload is rejected.
- Inventory reservation expires exactly 15 minutes after its recorded reservation timestamp; row locks and stock constraints protect against negative stock/overselling.
- Payment attempts are separate from order states and capped at three within the order payment deadline.
- An unknown payment result moves the attempt/reservation to reconciliation and does not release inventory on timer expiry; order details allow a fresh idempotent payment retry only after a terminal negative attempt.
- Refresh JWT is an HttpOnly cookie; access JWT is held in React memory. Cookie refresh/logout are CSRF-protected.
- OTP is purpose-bound, HMAC-hashed, short-lived, single-use and rate-limited; development console SMS and fake payment adapters are rejected in production settings.

## Production preparation

Production must not use the development `.env`. Create `.env.production` with:

- `DJANGO_SETTINGS_MODULE=config.settings.production`
- A unique `DJANGO_SECRET_KEY` of at least 50 characters (the production settings reject placeholders)
- `DEBUG=0`, correct `ALLOWED_HOSTS`, explicit CORS/CSRF origins
- Strong PostgreSQL credentials and Redis URL
- `SMS_ADAPTER=disabled` until a real `SMS_ADAPTER_CLASS` and credentials exist
- `PAYMENT_ADAPTER=disabled` until a real `PAYMENT_GATEWAY_ADAPTER_CLASS` is implemented, configured and verified
- S3-compatible bucket, endpoint and credentials

Then:

```bash
docker compose -f compose.prod.yaml --env-file .env.production up --build -d
```

The production web container exposes HTTP port 80. Put it behind a TLS-terminating reverse proxy/load balancer, configure trusted client-IP forwarding at that boundary, and configure HTTPS, domain, secure cookies, backups, log retention, firewalling, monitoring, and secrets management before public launch. Production SMS and payment checkout are unavailable until real adapters are supplied. Do not use the fake gateway or console SMS in production.


### Backups

The v1.1 policy requires encrypted daily PostgreSQL backups with 30-day retention and monthly restore drills. `scripts/backup-postgres.sh` and `scripts/restore-postgres.sh` use `age`; configure the host scheduler, off-host encrypted storage and private-key custody as described in `docs/operations/BACKUP-RESTORE.md`. These operations are not considered verified until a restore drill succeeds.

## Phase 3 implementation notes

- Each Django domain app owns its `urls.py`; `config/urls.py` composes those modules. Inventory intentionally has no customer-facing API endpoint.
- Cart services use a single package structure under `backend/apps/cart/services/`; no `services.py`/`services/` collision remains.
- Checkout API forwards the validated cart fingerprint to the checkout service.
- Shipping checkout selects only the configured fee record. A conditional database constraint permits only one configured shipping fee.
- Database constraints enforce multiples of 10 Rial for catalog prices, cart price snapshots, order amounts, payment amounts and shipping fees. Migrations reject invalid legacy amounts rather than rounding.
- OTP task messages carry only a challenge ID; the worker generates the code, starts a full two-minute delivery validity window and persists only its HMAC digest.
- Payment callback signatures are authenticated before gateway-reference lookup.
- Production Redis uses AOF with `appendfsync everysec`; Celery uses late acknowledgements, worker-lost rejection, one-message prefetch and JSON-only task serialization.
- Frontend pages, routes and API clients are split by domain. `Pages.tsx` remains only as a compatibility export barrel.
- Django's default test discovery includes cross-domain suites because they are located under installed app `tests/` packages. See `backend/tests/README.md`.

## Verification and remaining blockers

The Phase 3 final report is [`docs/FINAL_PHASE3_REPORT.md`](docs/FINAL_PHASE3_REPORT.md). The Phase 3 audit and verification evidence are in [`docs/audit/PHASE3_COMPREHENSIVE_AUDIT.md`](docs/audit/PHASE3_COMPREHENSIVE_AUDIT.md), [`docs/audit/requirement-traceability-matrix.md`](docs/audit/requirement-traceability-matrix.md), and [`docs/operations/VERIFICATION.md`](docs/operations/VERIFICATION.md). The Windows PowerShell guide is [`docs/operations/WINDOWS-POWERSHELL.md`](docs/operations/WINDOWS-POWERSHELL.md); environment variables are documented in [`docs/operations/ENVIRONMENT-VARIABLES.md`](docs/operations/ENVIRONMENT-VARIABLES.md); Docker and production setup are covered in `docs/operations/DOCKER-DEVELOPMENT.md` and `docs/operations/PRODUCTION-CONFIGURATION.md`.

The active build environment has no Django/DRF/Celery/PostgreSQL driver packages and no Docker. npm registry DNS returned `EAI_AGAIN`; therefore the frontend lockfile could not be generated. Direct frontend dependencies are exact pinned, but the first network-enabled `npm install` must generate and commit `frontend/package-lock.json` before `npm ci` can be used. No runtime success is claimed for checks that could not execute.

## API and data details

See [`docs/api/ENDPOINTS.md`](docs/api/ENDPOINTS.md), [`docs/database/SCHEMA.md`](docs/database/SCHEMA.md), and [`docs/architecture/OVERVIEW.md`](docs/architecture/OVERVIEW.md). Backup and restore procedures are in [`docs/operations/BACKUP-RESTORE.md`](docs/operations/BACKUP-RESTORE.md).

## Source documents

The two supplied v1.1 documents are copied verbatim to `docs/source/` and remain the source of truth.
