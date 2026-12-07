# Stage 1: Base image
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv

WORKDIR /app

# Stage 2: Builder (cài đặt dependencies bằng uv)
FROM base AS builder

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Stage 3: Runtime (image nhẹ chỉ chứa môi trường đã cài & mã nguồn)
FROM base AS runtime

# Cài postgresql-client để entrypoint.sh dùng lệnh pg_isready
RUN apt-get update && \
    apt-get install -y --no-install-recommends postgresql-client && \
    rm -rf /var/lib/apt/lists/*

# Tạo user thường (non-root)
RUN groupadd -r appgroup && useradd -r -g appgroup --create-home appuser

# Chép virtualenv từ builder (đặt tại /opt/venv để không bị đè khi mount volume /app)
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Chép mã nguồn dự án
COPY . .

# Thu thập static files cho production
RUN mkdir -p /app/staticfiles /app/media && \
    DJANGO_SECRET_KEY=build-only \
    POSTGRES_HOST=localhost \
    python manage.py collectstatic --noinput --settings=config.settings.prod

RUN chmod +x /app/entrypoint.sh && \
    chown -R appuser:appgroup /app

USER appuser

EXPOSE 8000

ENTRYPOINT ["/bin/sh", "/app/entrypoint.sh"]
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3"]
