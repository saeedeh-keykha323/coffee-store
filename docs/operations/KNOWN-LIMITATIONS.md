# Known Limitations and External Dependencies

## Environment-blocked validation

- Django, DRF, SimpleJWT, Celery and psycopg are absent in the active Python environment; Django startup, imports, URL resolver, model checks, migration loader and complete Django suite are NOT RUN.
- Docker/Compose executable is absent; image builds, service startup and runtime health are NOT RUN.
- PostgreSQL and Redis servers are unavailable; row-level lock/concurrency, migration execution, Celery delivery and reconciliation tests are NOT RUN.
- Frontend `node_modules` is absent. npm registry DNS failed with `EAI_AGAIN`; Vitest, React Testing Library and Vite build are NOT RUN. Global TypeScript can parse source but cannot complete semantic typechecking without the React/Vite/Vitest type packages.
- `frontend/package-lock.json` is absent until generated on a network-enabled machine; exact direct dependency pins are not a substitute for a transitive lockfile.

## Intentionally unconfigured services

- SMS provider: none. Production OTP delivery is unavailable until a real adapter and credentials are configured.
- Payment gateway: none. Real payment initiation/callback verification remains unavailable until a real gateway adapter and credentials are configured.
- Production S3 bucket/credentials are deployment configuration; actual object upload/retrieval has not been exercised.

## Operational deployment work

- Production HTTPS/TLS termination, firewall rules and trusted-proxy boundaries must be configured by the host operator.
- Daily encrypted backup scheduling, off-host storage, age private-key custody, monthly restore drill, monitoring and alerting are not executed in this environment.
- JSON logs are emitted to stdout and production Compose configures bounded Docker log rotation, but age-based 30-day log retention is not proven.
- Business audit retention for at least one year, RPO 24 hours and RTO 8 hours require actual host policy and restore evidence.

These are explicit verification or deployment dependencies, not claims of successful runtime behavior.
