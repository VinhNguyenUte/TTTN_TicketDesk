#!/usr/bin/env bash
set -euo pipefail

cd /srv/ticketdesk

echo "==> Pulling latest Docker image..."
docker compose -f docker-compose.prod.yml pull

echo "==> Running database migrations..."
docker compose -f docker-compose.prod.yml run --rm web python manage.py migrate --noinput

echo "==> Restarting services..."
docker compose -f docker-compose.prod.yml up -d --remove-orphans

echo "==> Waiting for health check..."
sleep 5
curl -fsS http://127.0.0.1:8000/healthz/ || { echo "Health check FAIL"; exit 1; }
echo "==> Deploy succeeded!"
