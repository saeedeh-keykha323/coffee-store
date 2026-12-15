#!/usr/bin/env bash
set -euo pipefail
umask 077

# Destructive restore. Run from repository root with Docker Compose and age.
: "${BACKUP_FILE:?Set BACKUP_FILE to the encrypted .dump.age file}"
: "${RESTORE_CONFIRM:?Set RESTORE_CONFIRM=YES after verifying the target database}"
[ "$RESTORE_CONFIRM" = "YES" ] || { echo 'RESTORE_CONFIRM must be YES.' >&2; exit 2; }
[ -f "$BACKUP_FILE" ] || { echo "Backup not found: $BACKUP_FILE" >&2; exit 2; }
COMPOSE_FILE=${COMPOSE_FILE:-compose.prod.yaml}
ENV_FILE=${ENV_FILE:-.env.production}

# age prompts for/uses the configured identity. Restore replaces matching
# objects in the selected database; use a separately provisioned recovery DB
# for routine monthly restore drills.
age -d "$BACKUP_FILE" | docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" \
  exec -T db sh -c 'pg_restore --clean --if-exists --exit-on-error --no-owner --no-acl -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
