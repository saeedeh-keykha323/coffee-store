# Windows PowerShell — local development and verification

This guide uses the repository's actual Compose services and current environment templates. The approved SMS and payment provider selections remain `none`; development-only console/fake adapters are not real integrations.

## Required software

- Windows 10/11 with WSL 2 enabled.
- Docker Desktop with the Docker Compose v2 plugin (recommended and required for the one-command stack).
- Git (optional, for source control).
- For running without Docker: Python 3.13.x, PostgreSQL 17.x, Redis 7.x, Node.js 22.x and npm 10.x.
- `age` is required only for encrypted backup/restore operations.

## 1. Prepare the environment

Open PowerShell in the repository root (the directory containing `compose.yaml`):

```powershell
Copy-Item .env.example .env
notepad .env
```

Change `DJANGO_SECRET_KEY` to a long random development-only value. The sample PostgreSQL password is for local development only. Keep `SMS_ADAPTER=console` and `PAYMENT_ADAPTER=fake` only in the development `.env`; never copy those settings into production.

## 2. Validate and start Docker Compose

```powershell
docker version
docker compose version
docker compose config
docker compose up --build -d
docker compose ps
```

Wait for `db`, `redis`, and `backend` health checks to become healthy. Inspect startup if needed:

```powershell
docker compose logs --tail 200 backend
docker compose logs --tail 100 celery_worker celery_beat
docker compose logs --tail 100 frontend
```

The development backend entrypoint applies migrations automatically. Run these explicit checks after startup:

```powershell
docker compose exec backend python manage.py check
docker compose exec backend python manage.py makemigrations --check --dry-run
docker compose exec backend python manage.py migrate --check
docker compose exec backend python manage.py test
```

Create the first administrator:

```powershell
docker compose exec backend python manage.py createsuperuser
```

Open:

- Store: `http://localhost:5173`
- API: `http://localhost:8000/api/health/` (health check)
- Swagger (development only): `http://localhost:8000/api/docs/`
- Django Admin: `http://localhost:8000/admin/`

In Django Admin, create a category, product, active product variant, and stock record. Configure the fixed shipping fee in Shipping Configurations before checkout.

## 3. Frontend checks inside Docker

```powershell
docker compose exec frontend npm install
docker compose exec frontend npm run typecheck
docker compose exec frontend npm test
docker compose exec frontend npm run build
```

`package-lock.json` could not be generated in the build environment because npm registry DNS resolution failed (`EAI_AGAIN`). The direct dependencies in `package.json` are exact-version pinned. The first network-enabled `npm install` generates `frontend/package-lock.json`; commit that file and use `npm ci` for subsequent deterministic installs. Until the lockfile exists, `npm ci` cannot run.

## 4. Run backend locally without Docker

Start PostgreSQL 17 and Redis 7 as Windows services (service names vary by installation). Confirm that the database and role from `.env` exist.

```powershell
Copy-Item .env.example .env
$envLines = Get-Content .env | Where-Object { $_ -match '^[A-Za-z_][A-Za-z0-9_]*=' }
foreach ($line in $envLines) {
    $parts = $line.Split('=', 2)
    [Environment]::SetEnvironmentVariable($parts[0], $parts[1], 'Process')
}
$env:POSTGRES_HOST = '127.0.0.1'
$env:REDIS_URL = 'redis://127.0.0.1:6379/0'
$env:DJANGO_SETTINGS_MODULE = 'config.settings.development'

Set-Location backend
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements\development.txt
python manage.py check
python manage.py migrate
python manage.py test
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8000
```

If PowerShell blocks activation for the current process, use:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Run the Celery worker and Beat in separate PowerShell windows. Repeat the environment loading and venv activation in each window:

```powershell
Set-Location backend
.\.venv\Scripts\Activate.ps1
celery -A config worker -l info
```

```powershell
Set-Location backend
.\.venv\Scripts\Activate.ps1
celery -A config beat -l info
```

## 5. Run the frontend locally

In another PowerShell window:

```powershell
Set-Location frontend
npm install
npm run typecheck
npm test
npm run build
npm run dev
```

The Axios API base defaults to `http://localhost:8000/api/v1/`; the health check is `http://localhost:8000/api/health/`. Set `VITE_API_BASE_URL` only if the API is hosted elsewhere. The access JWT stays in browser memory; the refresh token is an HttpOnly cookie.

## 6. PostgreSQL-specific verification

The inventory concurrency tests use `TransactionTestCase` and row-level locks. Run the complete suite with PostgreSQL, not SQLite:

```powershell
docker compose exec backend python manage.py test apps.orders.tests apps.inventory.tests apps.payments.tests
```

Do not treat SQLite or pure-Python tests as evidence that PostgreSQL locking works.

## 7. Useful maintenance commands

```powershell
# Inspect migrations without creating files
docker compose exec backend python manage.py makemigrations --check --dry-run

# Show applied migrations
docker compose exec backend python manage.py showmigrations

# Follow service logs
docker compose logs -f backend celery_worker celery_beat

# Stop services while preserving data volumes
docker compose down

# DESTRUCTIVE: remove PostgreSQL, Redis and media volumes
docker compose down -v
```

## Troubleshooting

- **`ModuleNotFoundError: django`:** activate the backend venv and install `backend/requirements/development.txt`, or rebuild the backend image.
- **Database connection refused:** verify PostgreSQL is healthy; inside Compose the host must be `db`, while a local process uses `127.0.0.1`.
- **Redis connection refused:** verify Redis service and `REDIS_URL` (`redis` inside Compose, `127.0.0.1` locally).
- **Checkout unavailable:** create exactly one configured fixed shipping fee in Django Admin.
- **Registration/recovery OTP unavailable:** local development should use `SMS_ADAPTER=console` with `DEBUG=True`; production intentionally remains unavailable until a real SMS adapter is configured.
- **Payment unavailable:** local development may use `PAYMENT_ADAPTER=fake`; this is a simulator only. Production remains unavailable until a real gateway adapter is implemented and verified.
- **CSRF 403:** refresh the page, ensure the frontend origin appears in `CSRF_TRUSTED_ORIGINS` and `CORS_ALLOWED_ORIGINS`, and do not disable CSRF protection.
- **`npm ci` reports a missing lockfile:** run `npm install` once on a network-enabled machine, commit `package-lock.json`, then use `npm ci`.
- **Production redirects loop or returns HTTPS errors:** configure the external TLS terminator to set a trusted `X-Forwarded-Proto: https`; do not expose the production backend directly.
