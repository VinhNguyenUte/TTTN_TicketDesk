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
for i in $(seq 1 15); do
  if curl -fsS http://127.0.0.1:8000/healthz/; then
    echo ""
    echo "==> Deploy succeeded!"
    exit 0
  fi
  echo "Health check attempt $i/15 failed, retrying in 3s..."
  sleep 3
done

echo "Health check FAIL"
docker compose -f docker-compose.prod.yml logs --tail 30 web
exit 1
