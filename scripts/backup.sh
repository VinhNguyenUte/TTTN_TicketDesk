#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="/srv/backup"
mkdir -p "$BACKUP_DIR"

TIMESTAMP=$(date +%F)
BACKUP_FILE="${BACKUP_DIR}/ticketdesk_${TIMESTAMP}.dump"

cd /srv/ticketdesk
source .env

echo "==> Backing up PostgreSQL to $BACKUP_FILE..."
docker compose -f docker-compose.prod.yml exec -T db \
  pg_dump -U "${POSTGRES_USER:-ticketdesk_user}" -Fc "${POSTGRES_DB:-ticketdesk}" > "$BACKUP_FILE"

echo "==> Cleaning backups older than 14 days..."
find "$BACKUP_DIR" -name "*.dump" -mtime +14 -delete

echo "==> Backup completed: $BACKUP_FILE"
