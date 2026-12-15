# Phase 3 — Verification and Environment Record

**Audit date:** 2026-12-14  
**Classification:** Partially verified; no end-to-end or production-readiness claim.

## Available tools and environment investigation

| Capability | Observed result |
|---|---|
| Python | 3.13.5 available |
| pytest | 9.0.2 available |
| Django / DRF / SimpleJWT / Celery / psycopg | Not installed in the active interpreter |
| Python package caches | No usable Django/DRF/Celery wheels found; filesystem search found no alternate Django environment or wheel |
| Package network | npm registry DNS resolution failed with `EAI_AGAIN`; no network-independent install source found |
| Node.js / npm | Node 22.16.0 and npm 10.9.2 available |
| TypeScript CLI | Global TypeScript 5.8.3 available; project declares TypeScript 5.9.3 |
| Frontend dependencies | `node_modules` absent; npm cache contains no usable project packages |
| Docker / Compose | Docker executable absent |
| PostgreSQL / Redis runtime | No local server/client utilities available in the active environment |
| YAML parser | PyYAML available |

## Executed checks — actual results

| Command / check | Result | Scope / limitation |
|---|---|---|
| `python -m compileall -q backend` | **PASS** | All backend Python files compile syntactically. Does not import Django or validate app startup. |
| `PYTHONPATH=backend python -m pytest -q backend/apps/orders/tests/test_business_rules.py backend/apps/orders/tests/test_financial_rules.py backend/apps/accounts/tests/test_mobile_normalization.py` | **10 passed** | Pure Python business rules, money rules and mobile normalization only. |
| PyYAML `safe_load` on `compose.yaml` and `compose.prod.yaml` | **PASS** | Both files parse; each declares six services. Not equivalent to `docker compose config`. |
| `bash -n` on development/production entrypoints and backup/restore scripts | **PASS** | Four shell scripts passed syntax parsing. Does not execute Docker/age/PostgreSQL operations. |
| Static migration dependency scan | **PASS** | 29 migration files across seven apps; all statically identified local-app migration dependencies resolve. Not Django's migration loader. |
| Static Python module/package collision scan | **PASS** | No remaining `.py` module with a same-name package directory; cart collision is removed. |
| Static app URL inventory | **PASS** | Seven app-owned `urls.py` modules present. Does not prove runtime resolution. |
| TypeScript `transpileModule` syntax parse | **PASS** | All 35 `.ts`/`.tsx` files parsed with zero syntax diagnostics and no transpiler crashes. This is not a type-check. |
| Static relative TypeScript import resolution | **PASS** | All relative TS/TSX imports resolve to a file or index module. Does not resolve external packages. |
| `tsc --noEmit --pretty false` | **BLOCKED — not a valid typecheck** | 527 diagnostics: TS2875=18, TS2307=35, TS7026=437, TS7006=35, TS2339=2. React/React Router/Axios/Vitest/Vite packages and JSX declarations are absent. The one local missing `Link` import found during review was fixed; no non-dependency diagnostic codes remain. A real typecheck remains unverified. |
| `npm install --package-lock-only --ignore-scripts --no-audit --no-fund` | **BLOCKED** | npm registry fetch failed with DNS `EAI_AGAIN`; no `package-lock.json` was generated. Exact direct dependency versions are pinned. |

## Not executed / blocked

| Check | Status | Exact reason |
|---|---|---|
| `python manage.py check` | **ATTEMPTED — BLOCKED** | Exited with `ModuleNotFoundError: No module named 'django'`. |
| `python manage.py makemigrations --check --dry-run` | NOT RUN | Django is not installed; no migration state loader. |
| `python manage.py migrate --plan` / apply migrations | NOT RUN | Django and PostgreSQL runtime are unavailable. |
| Full `python manage.py test` suite | NOT RUN | Django is not installed. Tests have been moved under installed app packages for normal Django discovery. |
| URL resolver / app import checks | NOT RUN | Django/DRF imports unavailable. Route tests are authored. |
| Model/serializer/API/permission/security tests | NOT RUN | Django runtime unavailable. |
| PostgreSQL `TransactionTestCase` concurrency suite | NOT RUN | PostgreSQL server and Docker unavailable. Static code review is not proof of row-level lock correctness. |
| Celery worker/Beat and Redis delivery/reconciliation | NOT RUN | Celery/Redis packages/services unavailable. |
| Vitest / React Testing Library | NOT RUN | `node_modules` absent and npm registry DNS failed. |
| Full TypeScript typecheck | NOT RUN successfully | `tsc` executed but blocked by missing frontend dependencies and Vite type declarations. |
| Vite production build | NOT RUN | Vite and React packages absent. |
| `docker compose config`, image builds, service startup | NOT RUN | Docker executable absent. YAML parsing alone is not Compose validation. |
| PostgreSQL health, Redis health, Celery health, media upload/retrieval | NOT RUN | Required services unavailable. |
| Real SMS/payment/S3 provider tests | NOT RUN / intentionally unconfigured | SMS and payment provider selections remain `none`; S3 bucket/credentials are deployment-specific. No fake production integration was added. |
| Encrypted backup execution and monthly restore drill | NOT RUN | No Docker/PostgreSQL/age identity or production recovery environment. Scripts were syntax-checked only. |
| 30-day log retention, one-year audit retention, RPO/RTO | NOT VERIFIED | Host retention, backup scheduling/off-host storage, restore evidence and monitoring are operational responsibilities. |

## Tests authored but not executed

- Domain URL module and route-resolution tests.
- Cart service package import regression test.
- Checkout API contract test proving `cart_fingerprint` reaches `create_order`.
- OTP Celery payload test proving only challenge ID is sent to the broker.
- Shipping singleton, fee validation and database constraint tests.
- Catalog/cart/order/payment monetary database-constraint tests.
- Inventory stock/reservation constraint tests.
- Existing cross-domain workflow tests, including inventory, payment, reconciliation, idempotency and PostgreSQL concurrency tests.
- Existing frontend auth, checkout, API refresh, payment-result and currency tests.

## Reproduction commands on a provisioned environment

```powershell
# From repository root, after Docker Desktop is installed and running
docker compose config
docker compose up --build -d
docker compose exec backend python manage.py check
docker compose exec backend python manage.py makemigrations --check --dry-run
docker compose exec backend python manage.py migrate --plan
docker compose exec backend python manage.py test
docker compose exec frontend npm install
docker compose exec frontend npm run typecheck
docker compose exec frontend npm test
docker compose exec frontend npm run build
```

For PostgreSQL transaction tests:

```powershell
docker compose exec backend python manage.py test apps.orders.tests apps.inventory.tests apps.payments.tests
```

For deterministic frontend installs, first generate and commit `frontend/package-lock.json` from a network-enabled machine with `npm install`, then change subsequent clean installs to `npm ci` (Dockerfiles already prefer `npm ci` when the lockfile exists).

Production Redis is configured for AOF (`appendfsync everysec`) and Celery is configured for late acknowledgement, worker-lost rejection, one-message prefetch, JSON-only task serialization and a one-hour visibility timeout. These settings were source-reviewed and YAML/Python parsed only; Redis/Celery restart and crash-recovery behavior is NOT RUN.

The project must not be described as fully verified until the blocked checks above have actually passed, especially Django startup/migrations, PostgreSQL concurrency, frontend typecheck/build, Docker runtime, provider adapters and operational restore tests.
