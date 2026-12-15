# Test Execution Guide

## Backend

Run from `backend/` with the development virtual environment active and PostgreSQL available:

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate --plan
python manage.py test
```

The Django test runner discovers tests under installed app packages. Important cross-domain suites are under `apps.orders.tests`; domain suites are under `apps.accounts.tests`, `apps.inventory.tests`, `apps.payments.tests` and `apps.shipping.tests`.

For transaction/locking tests, use PostgreSQL. Do not substitute SQLite and report the concurrency behavior as verified:

```powershell
python manage.py test apps.orders.tests apps.inventory.tests apps.payments.tests
```

## Frontend

Run from `frontend/` after `npm install` has generated the lockfile:

```powershell
npm ci
npm run typecheck
npm test
npm run build
```

`npm ci` requires `package-lock.json`. The lockfile could not be generated in the current environment because npm registry DNS resolution failed; no fabricated lockfile is included.

## Test evidence policy

A source test that exists but has not executed is NOT RUN. Python compilation is not Django import/startup validation. TypeScript transpilation is not a semantic typecheck. YAML parsing is not `docker compose config`. A shell syntax check is not an execution of backup/restore. Report the exact command and environment for every executed check; see `docs/operations/VERIFICATION.md` for the Phase 3 record.
