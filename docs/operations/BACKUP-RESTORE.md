# Backup and Restore Runbook

The v1.1 operational policy requires encrypted daily PostgreSQL backups, 30-day retention, a monthly restore test, RPO 24 hours and RTO 8 hours. These scripts provide the repository-side backup/restore mechanism; scheduling, off-host storage, key custody and alerting must be configured by the deployment operator.

## Requirements

- Docker Compose plugin and access to the production Compose project.
- `age` installed on the operations host.
- A dedicated age recipient public key in `BACKUP_AGE_RECIPIENT` and its private identity stored separately/off-host.
- An access-controlled, encrypted backup destination. The local `backups/` directory should be mounted on encrypted storage and copied to a separate failure domain.

## Daily encrypted backup

```bash
export BACKUP_AGE_RECIPIENT='age1...'
export BACKUP_DIR=/secure/off-host-mount/coffee-store
./scripts/backup-postgres.sh
```

Schedule once per day using the host's approved scheduler. The script streams a custom-format `pg_dump` directly into age encryption and deletes encrypted local backup files older than 30 days. Verify exit status and backup object size; alert on missing/failed daily backups.

## Monthly restore drill

Restore into an isolated recovery database/environment, not over the live production database:

```bash
export BACKUP_FILE=/secure/off-host-mount/coffee-store/coffee-store-postgres-YYYYMMDDTHHMMSSZ.dump.age
export RESTORE_CONFIRM=YES
./scripts/restore-postgres.sh
```

The restore script is destructive to the configured target database. Provision a separate recovery environment and use a matching database/Compose env file before running it. After restore, run Django checks and application smoke tests, confirm order/payment/inventory relationships, record elapsed recovery time, and retain the drill report.

## Key and data handling

- Never commit backup files, database dumps, age identities or credentials.
- Keep the private age identity separate from the backup destination.
- Do not use the development `.env` for production backup/restore.
- A successful `pg_dump` is not a successful restore test. RPO/RTO compliance remains unverified until a real monthly drill is recorded.


## Log retention and audit retention

The application emits JSON logs to stdout. Production Compose configures bounded Docker `json-file` rotation, but size/file rotation alone does not prove a 30-day age-based retention window. The hosting operator must export or retain operational logs for at least 30 days and monitor retention. Business audit records (order/payment status history, payment events/exceptions and stock movements) are persisted in PostgreSQL and must be retained for at least one year; do not purge these rows through routine administration. Retention compliance is not verified until the host log policy and database retention/backup evidence are documented.
