# Docker Development Guide

## Prerequisites

- Docker Desktop with Docker Compose v2.
- Windows users: WSL 2 enabled.
- Repository root containing `compose.yaml`.

## Start

```powershell
Copy-Item .env.example .env
# Replace DJANGO_SECRET_KEY with a unique development secret.
docker compose config
docker compose up --build -d
docker compose ps
```

Services: PostgreSQL 17, Redis 7, Django backend, Celery worker, Celery Beat and Vite frontend. PostgreSQL and Redis have health checks. The backend waits for both. Worker/Beat wait for the backend and Redis. Development media is stored in the persistent `media_data` volume.

The frontend container runs `npm install` while no lockfile exists and `npm ci` once `frontend/package-lock.json` is committed. Because the lockfile is currently absent, the first install requires npm registry access. Run `npm install` on a network-enabled machine and commit the generated lockfile before relying on deterministic clean installs.

## Useful commands

```powershell
docker compose logs -f backend celery_worker celery_beat
docker compose logs -f frontend
docker compose exec backend python manage.py check
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py test
docker compose exec backend python manage.py createsuperuser
docker compose exec frontend npm run typecheck
docker compose exec frontend npm test
docker compose exec frontend npm run build
docker compose down
```

## Local endpoints

- Store: `http://localhost:5173`
- API health: `http://localhost:8000/api/health/`
- Swagger UI (DEBUG only): `http://localhost:8000/api/docs/`
- Django Admin: `http://localhost:8000/admin/`

There is no API-root endpoint at `/api/v1/`; `/api/v1/` is the versioned prefix for the individual endpoints listed in `docs/api/ENDPOINTS.md`.

## Development provider behavior

- `SMS_ADAPTER=console` is a development-only OTP adapter. It exposes a development code only in DEBUG/test workflows.
- `PAYMENT_ADAPTER=fake` is a development-only simulator. It is not a real gateway and must never be enabled in production.
- Neither fake adapter may be used to claim a real SMS delivery or financial transaction.

## Data volumes

`postgres_data` persists PostgreSQL; `media_data` persists local development media. `docker compose down` preserves them. `docker compose down -v` deletes them and is destructive.
