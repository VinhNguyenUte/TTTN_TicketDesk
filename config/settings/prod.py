import os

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

# Cấu hình bảo mật bổ sung cho Production
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
# Bật khi deploy HTTPS thật:
# CSRF_COOKIE_SECURE = True
# SESSION_COOKIE_SECURE = True
# SECURE_SSL_REDIRECT = True
