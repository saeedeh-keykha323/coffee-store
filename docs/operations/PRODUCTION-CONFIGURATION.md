# Production Configuration Guide

Production deployment is not self-contained HTTPS. `compose.prod.yaml` serves the built React application through Nginx on host port 80 and proxies API traffic to Django. Place a trusted TLS terminator/load balancer in front, restrict direct access to the Nginx origin, and ensure only that trusted proxy can assert `X-Forwarded-Proto: https`. Do not expose the backend container publicly.

## Required before deployment

1. Provision a supported host with Docker Engine/Compose v2 and persistent encrypted volumes.
2. Configure DNS and TLS at the trusted edge.
3. Copy `.env.production.example` to `.env.production` and replace every placeholder.
4. Set a unique `DJANGO_SECRET_KEY` (at least 50 characters), strong PostgreSQL password, exact host allowlist, HTTPS CORS/CSRF origins and HTTPS frontend base URL.
5. Provision S3-compatible object storage and set a real bucket and region. Configure both access-key variables or use a workload identity/instance role.
6. Keep `SMS_ADAPTER=disabled` and `PAYMENT_ADAPTER=disabled` until actual providers are selected and adapters, credentials, callback authentication and server-to-server verification are implemented and tested.
7. Configure off-host encrypted backups, age key custody, daily scheduling, log export/retention, monitoring and alerting.

## Validate and deploy

```powershell
docker compose --env-file .env.production -f compose.prod.yaml config
docker compose --env-file .env.production -f compose.prod.yaml build
docker compose --env-file .env.production -f compose.prod.yaml up -d
docker compose --env-file .env.production -f compose.prod.yaml ps
docker compose --env-file .env.production -f compose.prod.yaml logs --tail 200 backend celery_worker celery_beat frontend
```

Run migrations through the backend container after database health is confirmed:

```powershell
docker compose --env-file .env.production -f compose.prod.yaml exec backend python manage.py check
docker compose --env-file .env.production -f compose.prod.yaml exec backend python manage.py migrate
```

Production settings fail startup for known unsafe placeholders/defaults and missing required S3 storage configuration. Swagger/schema routes are DEBUG-only. Production Nginx serves built static assets; Django development media serving is disabled.

## Operational boundary

The Compose file is a deployment foundation, not proof of production readiness. The environment used for this phase has no Docker runtime, PostgreSQL server, Redis server or real external provider. TLS, proxy trust boundaries, host firewalling, S3 permissions, provider behavior, encrypted backup/restore, log retention, monitoring and RPO/RTO must be validated in the actual deployment environment.
