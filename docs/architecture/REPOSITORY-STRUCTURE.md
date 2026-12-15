# Repository Structure — Phase 3

```text
coffee-store/
├── backend/
│   ├── config/                 # Django settings, URL composition, Celery app/schedule
│   ├── apps/
│   │   ├── accounts/           # Custom user, OTP, JWT, recovery, addresses
│   │   ├── catalog/            # Categories, products, variants, product images
│   │   ├── cart/               # Authenticated persistent cart
│   │   ├── inventory/          # Stock ledger, reservations, adjustments
│   │   ├── orders/             # Checkout, order snapshots and lifecycle
│   │   ├── payments/           # Attempts, callback verification, reconciliation
│   │   └── shipping/           # Fixed fee and shipment records
│   ├── common/                 # Money, permissions, exceptions, logging, health
│   ├── requirements/           # Exact-pinned base/dev/prod Python requirements
│   └── manage.py
├── frontend/
│   ├── src/
│   │   ├── components/         # Shared layout and product UI
│   │   ├── context/            # Auth context (access JWT in memory)
│   │   ├── hooks/              # Shared request hook
│   │   ├── pages/              # Domain-oriented customer pages
│   │   ├── routes/             # React Router composition
│   │   ├── services/api/       # Axios refresh transport and domain clients
│   │   ├── styles/             # RTL and Tailwind styles
│   │   └── utils/              # Currency and formatting
│   ├── tests/                  # Vitest and React Testing Library
│   └── package.json
├── docker/
│   ├── development/entrypoint.sh
│   └── production/entrypoint.sh
├── scripts/                    # Encrypted PostgreSQL backup/restore
├── docs/
│   ├── source/                 # Immutable approved v1.1 references
│   ├── architecture/           # Architecture and repository map
│   ├── api/                    # Endpoint inventory
│   ├── database/               # Model/migration overview
│   ├── audit/                  # Finding register and traceability matrix
│   └── operations/             # Setup, verification, provider, backup runbooks
├── Dockerfile.dev
├── Dockerfile.prod
├── Dockerfile.frontend.prod
├── compose.yaml
└── compose.prod.yaml
```

Each domain app owns its `urls.py`, `views.py`, models, serializers package, services, admin and tests. Inventory intentionally has no customer-facing API routes; it is exposed through domain services and Django Admin. `config/urls.py` composes the seven URL modules and owns only cross-cutting health, admin, documentation and development media routes.

Frontend page modules are grouped by domain. `Pages.tsx` remains only as a compatibility export barrel; it is not the page implementation. API transport/refresh behavior is in `services/api/client.ts`; domain endpoints are in their respective client modules.

No React Admin application is part of the MVP.
