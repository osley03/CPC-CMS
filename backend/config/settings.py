import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def load_local_env(path):
    """Load unquoted or simply quoted KEY=VALUE entries without overriding real env vars."""
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        name = name.strip()
        if name and name not in os.environ:
            os.environ[name] = value.strip().strip('"').strip("'")


load_local_env(BASE_DIR.parent / ".env")
DEBUG = os.getenv("DJANGO_DEBUG") == "1"
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "")
if DEBUG and not SECRET_KEY:
    SECRET_KEY = "development-only-icpcms-secret"
if len(SECRET_KEY) < 50 and not DEBUG:
    raise ImproperlyConfigured("Set DJANGO_SECRET_KEY to a strong random secret.")
ALLOWED_HOSTS = os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
ROOT_URLCONF = "config.urls"
INSTALLED_APPS = [
    "django.contrib.auth", "django.contrib.contenttypes", "django.contrib.sessions",
    "rest_framework", "drf_spectacular", "apps.accounts", "apps.complaints", "apps.casework", "apps.evidence", "apps.notifications", "apps.education", "apps.reporting", "apps.partners", "apps.administration", "apps.recalls", "apps.ai_assistant", "apps.legal", "apps.mediation",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "config.middleware.Cors",
    "config.middleware.PrivateApiResponses",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
if os.getenv("POSTGRES_HOST"):
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": os.environ["POSTGRES_HOST"],
        "PORT": os.getenv("POSTGRES_PORT", "5432"),
        "NAME": os.environ["POSTGRES_DB"],
        "USER": os.environ["POSTGRES_USER"],
        "PASSWORD": os.environ["POSTGRES_PASSWORD"],
        **({"OPTIONS": {"sslmode": os.environ["POSTGRES_SSLMODE"]}} if os.getenv("POSTGRES_SSLMODE") else {}),
        # Vercel functions are short-lived; do not retain Supabase pooler connections
        # between requests, especially during frequent browser refreshes.
        "CONN_MAX_AGE": 0,
        "CONN_HEALTH_CHECKS": True,
    }}
elif DEBUG:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": os.getenv("ICPCMS_DEV_DB", BASE_DIR / "local.sqlite3")}}
else:
    raise ImproperlyConfigured("PostgreSQL is required outside development.")
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LANGUAGE_CODE = "en-zw"
TIME_ZONE = "Africa/Harare"
USE_TZ = True
SECURE_SSL_REDIRECT = not DEBUG
SECURE_HSTS_SECONDS = 31536000 if not DEBUG else 0
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_AGE = 28800
SESSION_COOKIE_SAMESITE = "Lax"
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
development_origins = "http://127.0.0.1:5173,http://localhost:5173" if DEBUG else ""
CSRF_TRUSTED_ORIGINS = list(filter(None, os.getenv("DJANGO_TRUSTED_ORIGINS", development_origins).split(",")))
CORS_ALLOWED_ORIGINS = set(filter(None, os.getenv("ICPCMS_CORS_ORIGINS", "").split(",")))
if os.getenv("ICPCMS_CROSS_ORIGIN") == "1":
    SESSION_COOKIE_SAMESITE = CSRF_COOKIE_SAMESITE = "None"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.Argon2PasswordHasher", "django.contrib.auth.hashers.PBKDF2PasswordHasher"]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 25,
}
SPECTACULAR_SETTINGS = {"TITLE": "ICPCMS API", "VERSION": "1.0.0", "SERVE_INCLUDE_SCHEMA": False}

PUBLIC_APP_URL = os.getenv("ICPCMS_PUBLIC_URL", "http://localhost:5173").rstrip("/")
EMAIL_BACKEND = ("django.core.mail.backends.console.EmailBackend" if DEBUG
                 else "django.core.mail.backends.smtp.EmailBackend")
EMAIL_HOST = os.getenv("ICPCMS_SMTP_HOST", "localhost")
EMAIL_PORT = int(os.getenv("ICPCMS_SMTP_PORT", "587"))
EMAIL_HOST_USER = os.getenv("ICPCMS_SMTP_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("ICPCMS_SMTP_PASSWORD", "")
EMAIL_USE_TLS = not DEBUG
EMAIL_TIMEOUT = 10
DEFAULT_FROM_EMAIL = os.getenv("ICPCMS_FROM_EMAIL", "icpcms@localhost")
PASSWORD_RESET_TIMEOUT = 3600

CLAMD_HOST = os.getenv("ICPCMS_CLAMD_HOST", "")
CLAMD_PORT = int(os.getenv("ICPCMS_CLAMD_PORT", "3310"))
EVIDENCE_DIR = Path(os.getenv("ICPCMS_EVIDENCE_DIR", BASE_DIR / "private-evidence"))
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    "evidence": {"BACKEND": "django.core.files.storage.FileSystemStorage", "OPTIONS": {
        "location": EVIDENCE_DIR, "file_permissions_mode": 0o600, "directory_permissions_mode": 0o700,
    }},
}
if os.getenv("ICPCMS_EVIDENCE_BUCKET"):
    STORAGES["evidence"] = {"BACKEND": "storages.backends.s3.S3Storage", "OPTIONS": {
        "bucket_name": os.environ["ICPCMS_EVIDENCE_BUCKET"],
        "endpoint_url": os.getenv("ICPCMS_EVIDENCE_ENDPOINT") or None,
        "region_name": os.getenv("AWS_REGION", "us-east-1"),
        "default_acl": None,
        "file_overwrite": False,
        "object_parameters": {"ServerSideEncryption": "AES256"},
    }}
ICPCMS_TOTP_KEY = os.getenv("ICPCMS_TOTP_KEY", "")
ICPCMS_INITIAL_ADMIN_TOKEN = os.getenv("ICPCMS_INITIAL_ADMIN_TOKEN", "")
ICPCMS_TRUST_GATEWAY = os.getenv("ICPCMS_TRUST_GATEWAY") == "1"

CELERY_BROKER_URL = os.getenv("ICPCMS_REDIS_URL", "redis://localhost:6379/0")
CELERY_TASK_SERIALIZER = "json"
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_TIMEZONE = TIME_ZONE
ICPCMS_ESCALATION_GRACE_HOURS = max(0, int(os.getenv("ICPCMS_ESCALATION_GRACE_HOURS", "24")))
CELERY_BEAT_SCHEDULE = {
    "scan-overdue-tasks": {"task": "apps.casework.tasks.scan_overdue_tasks", "schedule": 300.0},
    "deliver-notices": {"task": "apps.notifications.tasks.deliver_notices", "schedule": 60.0},
    "scan-private-evidence": {"task": "apps.evidence.tasks.process_evidence", "schedule": 60.0},
}

ICPCMS_AI_URL = os.getenv("ICPCMS_AI_URL", "")
ICPCMS_AI_MODEL = os.getenv("ICPCMS_AI_MODEL", "")[:120]
ICPCMS_AI_APPROVAL = os.getenv("ICPCMS_AI_APPROVAL", "")[:100]
