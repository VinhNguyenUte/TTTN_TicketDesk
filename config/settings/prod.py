import os

import sentry_sdk

from .base import *  # noqa: F403

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = False

# Lấy SECRET_KEY từ biến môi trường của hệ thống server
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "change-me-in-production")

# Domain hoặc IP của server production
ALLOWED_HOSTS = [
    h.strip()
    for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if h.strip()
]

CSRF_TRUSTED_ORIGINS = [
    o.strip()
    for o in os.environ.get(
        "CSRF_TRUSTED_ORIGINS", "http://localhost,https://localhost"
    ).split(",")
    if o.strip()
]

# Database cho production (hỗ trợ cả POSTGRES_* và DB_*)
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("POSTGRES_DB")
        or os.environ.get("DB_NAME", "ticketdesk"),
        "USER": os.environ.get("POSTGRES_USER")
        or os.environ.get("DB_USER", "ticketdesk_user"),
        "PASSWORD": os.environ.get("POSTGRES_PASSWORD")
        or os.environ.get("DB_PASSWORD", ""),
        "HOST": os.environ.get("POSTGRES_HOST") or os.environ.get("DB_HOST", "db"),
        "PORT": os.environ.get("POSTGRES_PORT") or os.environ.get("DB_PORT", "5432"),
    }
}

# Cấu hình bảo mật khi đứng sau Nginx HTTPS (bật SECURE_SSL=true khi đã gắn SSL)
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

if os.environ.get("SECURE_SSL", "false").lower() == "true":
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 3600

# Giám sát lỗi với Sentry
SENTRY_DSN = os.environ.get("SENTRY_DSN", "")
if SENTRY_DSN:
    sentry_sdk.init(
        dsn=SENTRY_DSN,
        environment=os.environ.get("ENVIRONMENT", "production"),
        traces_sample_rate=0.1,
    )
