#!/usr/bin/env bash
set -euo pipefail
umask 077

# Run from the repository root on an operations host with Docker Compose and age.
# The recipient key is public; keep the matching age identity private/off-host.
: "${BACKUP_AGE_RECIPIENT:?Set BACKUP_AGE_RECIPIENT to the age public recipient}"
BACKUP_DIR=${BACKUP_DIR:-./backups}
COMPOSE_FILE=${COMPOSE_FILE:-compose.prod.yaml}
ENV_FILE=${ENV_FILE:-.env.production}
mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
OUTPUT="$BACKUP_DIR/coffee-store-postgres-$STAMP.dump.age"
trap 'rm -f "$OUTPUT"' ERR INT TERM

# Custom-format pg_dump supports selective/clean restoration. Encryption occurs
# on the operations host; plaintext is streamed and never written to disk.
docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" exec -T db \
  sh -c 'pg_dump -Fc --no-owner --no-acl -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  | age -r "$BACKUP_AGE_RECIPIENT" -o "$OUTPUT"

# Keep 30 days of encrypted backups. The directory must be on encrypted,
# access-controlled storage and copied off-host according to the runbook.
find "$BACKUP_DIR" -type f -name 'coffee-store-postgres-*.dump.age' -mmin +43200 -delete
trap - ERR INT TERM
printf 'Encrypted PostgreSQL backup created: %s\n' "$OUTPUT"
