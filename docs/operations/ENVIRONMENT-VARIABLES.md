# Environment Variables

The repository contains templates only. Copy `.env.example` to `.env` for local development or `.env.production.example` to `.env.production` for a production deployment. Never commit the copied files.

| Variable | Used by | Development | Production |
|---|---|---|---|
| `DJANGO_SETTINGS_MODULE` | Django | `config.settings.development` | `config.settings.production` |
| `DJANGO_SECRET_KEY` | Django signing/password reset | Unique local secret | Unique random secret, at least 50 characters; placeholders rejected |
| `DEBUG` | Django | `1` | `0`; production module forces false |
| `ALLOWED_HOSTS` | Django | Local hosts/container names | Explicit host allowlist; wildcard rejected |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | PostgreSQL/Django | Sample local-only values | Strong unique credentials; sample/default rejected |
| `POSTGRES_HOST`, `POSTGRES_PORT` | Django | Compose overrides host to `db`; local process uses `127.0.0.1` | Compose overrides host to `db`; port defaults to `5432` |
| `POSTGRES_SSLMODE` | Django | Usually unset | Optional PostgreSQL TLS mode, e.g. `verify-full` when supported by host |
| `REDIS_URL` | Celery | `redis://redis:6379/0` | Private Redis service URL; do not expose publicly |
| `CORS_ALLOWED_ORIGINS` | CORS | `http://localhost:5173` | Explicit HTTPS frontend origins only |
| `CSRF_TRUSTED_ORIGINS` | CSRF | `http://localhost:5173` | Explicit HTTPS frontend origins only |
| `FRONTEND_BASE_URL` | Auth/payment return links | `http://localhost:5173` | HTTPS frontend base URL |
| `SMS_ADAPTER` | Accounts | `console` | `disabled` until a real adapter is selected |
| `SMS_ADAPTER_CLASS` | Accounts | Empty; optional adapter import path | Real provider adapter import path after implementation/selection |
| `PAYMENT_ADAPTER` | Payments | `fake` (development simulator only) | `disabled` until a real gateway is selected |
| `PAYMENT_GATEWAY_ADAPTER_CLASS` | Payments | Empty | Real gateway adapter import path after implementation/selection |
| `VITE_API_BASE_URL` | Vite frontend | `http://localhost:8000/api/v1/` | Build-time API base; production Compose uses `/api/v1/` |
| `LOG_LEVEL` | Python logging | `INFO` | `INFO` or stricter operational policy |
| `AWS_STORAGE_BUCKET_NAME` | Production media | Not required | Real S3-compatible bucket; mandatory |
| `AWS_S3_REGION_NAME` | Production media | Not required | Real bucket region; mandatory |
| `AWS_S3_ENDPOINT_URL` | Production media | Not required | Optional HTTPS S3-compatible endpoint |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | Production media | Not required | Configure both, or leave both empty when using a workload/instance role |
| `AWS_S3_ADDRESSING_STYLE` | Production media | Not required | `path` or provider-supported addressing style |
| `BACKUP_AGE_RECIPIENT` | Backup script | Not required | Age recipient public key; keep private identity off-host |
| `BACKUP_DIR` | Backup script | Not required | Encrypted backup destination on protected/off-host storage |
| `BACKUP_FILE` | Restore script | Not required | Exact encrypted backup file to restore |
| `RESTORE_CONFIRM` | Restore script | Not required | Must equal `YES`; restore is destructive to the target database |

## Security notes

- The production settings reject short/placeholder Django secrets, default database passwords, wildcard hosts/origins, non-HTTPS frontend/CORS/CSRF origins, development/fake adapters and missing S3 bucket/region values.
- Do not set `SMS_ADAPTER=console` or `PAYMENT_ADAPTER=fake` in production.
- `VITE_API_BASE_URL` is compiled into the frontend bundle; it must not contain secrets.
- Access JWT is held in React memory. Refresh JWT is HttpOnly and is not readable by JavaScript.
- The refresh cookie name, `SameSite=Lax`, `Secure` behavior and `/api/v1/auth/` path are configured in Django settings. Development explicitly disables only the Secure flag because localhost uses HTTP.
