"""Base settings shared by every environment.

No Django ORM models hold application data (FR-080). Application data lives in
Supabase PostgreSQL schema `app` and is accessed via services/db.py.
"""
import os
from pathlib import Path

from django.utils.translation import gettext_lazy as _

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None

BASE_DIR = Path(__file__).resolve().parent.parent.parent
if load_dotenv:
    load_dotenv(BASE_DIR / ".env")


def env(name, default=None):
    return os.environ.get(name, default)


def env_bool(name, default=False):
    return str(env(name, str(default))).lower() in ("1", "true", "yes", "on")


def env_list(name, default=""):
    return [v.strip() for v in env(name, default).split(",") if v.strip()]


SECRET_KEY = env("DJANGO_SECRET_KEY", "")
DEBUG = env_bool("DJANGO_DEBUG", False)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS", "")

INSTALLED_APPS = [
    "django.contrib.staticfiles",
    "django.contrib.messages",
    "django.contrib.humanize",
    "rest_framework",
    "apps.core",
    "apps.accounts",
    "apps.profiles",
    "apps.catalog",
    "apps.listings",
    "apps.market_prices",
    "apps.offers",
    "apps.orders",
    "apps.notifications",
    "apps.support",
    "apps.staff",
    "apps.audit",
    "apps.api",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "apps.core.middleware.SecurityHeadersMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "apps.core.middleware.LanguageMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.core.middleware.ServiceUnavailableMiddleware",
    "apps.accounts.middleware.SupabaseSessionMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.template.context_processors.i18n",
                "django.template.context_processors.csrf",
                "django.contrib.messages.context_processors.messages",
                "apps.core.context_processors.platform",
            ],
        },
    }
]

# Django itself needs no database: sessions are signed cookies, no auth/admin/contenttypes.
DATABASES = {}
SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"
MESSAGE_STORAGE = "django.contrib.messages.storage.cookie.CookieStorage"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 60 * 60 * 12
CSRF_COOKIE_SAMESITE = "Lax"
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; "
    "font-src 'self'; "
    "connect-src 'self'; "
    "frame-ancestors 'none'; "
    "base-uri 'self'; "
    "form-action 'self'; "
    "object-src 'none'"
)
PERMISSIONS_POLICY = "geolocation=(), microphone=(), camera=(), payment=(), usb=(), interest-cohort=()"
LANGUAGE_COOKIE_SECURE = False

# Application database (Supabase PostgreSQL). Server-only connection string.
APP_DATABASE_URL = env("DATABASE_URL", "")
# Disable psycopg3 automatic server-side prepared statements for Supabase PgBouncer transaction pooler compatibility.
DB_PREPARE_THRESHOLD = None
DB_CONNECT_TIMEOUT = int(env("DB_CONNECT_TIMEOUT", "10"))
DB_CONNECTION_OPTIONS = env("DB_CONNECTION_OPTIONS", "-c search_path=app,public")

# Supabase Auth
SUPABASE_URL = env("SUPABASE_URL", "")
SUPABASE_ANON_KEY = env("SUPABASE_ANON_KEY", "")          # public by design
SUPABASE_JWT_SECRET = env("SUPABASE_JWT_SECRET", "")      # server-only (HS256 projects)
SUPABASE_JWT_AUDIENCE = env("SUPABASE_JWT_AUDIENCE", "authenticated")
# Server-only; used solely for staff-assisted account recovery (FR-014). Optional.
SUPABASE_SERVICE_ROLE_KEY = env("SUPABASE_SERVICE_ROLE_KEY", "")
# "supabase" in every deployed environment. "local" is a dev/test-only provider (see ADR-0003).
AUTH_PROVIDER = env("AUTH_PROVIDER", "supabase")
LOCAL_AUTH_JWT_SECRET = env("LOCAL_AUTH_JWT_SECRET", "")

# Optional standards-based Web Push (VAPID). Off unless configured.
WEBPUSH_VAPID_PUBLIC_KEY = env("WEBPUSH_VAPID_PUBLIC_KEY", "")
WEBPUSH_VAPID_PRIVATE_KEY = env("WEBPUSH_VAPID_PRIVATE_KEY", "")
WEBPUSH_CONTACT = env("WEBPUSH_CONTACT", "mailto:admin@example.invalid")
WEBPUSH_ALLOWED_HOST_SUFFIXES = env_list("WEBPUSH_ALLOWED_HOST_SUFFIXES", "")

APP_BASE_URL = env("APP_BASE_URL", "http://127.0.0.1:8000")
PRIVACY_NOTICE_VERSION = "2026-12-01-draft"

# Login throttling (FR-010)
LOGIN_MAX_FAILURES = 5
LOGIN_WINDOW_MINUTES = 15
LOGIN_LOCKOUT_MINUTES = 15
LOGIN_ATTEMPT_RETENTION_HOURS = 24
# Trusted client-IP headers overwritten by hosting edge (empty in local dev/tests).
TRUSTED_CLIENT_IP_HEADERS = ()

# i18n
LANGUAGE_CODE = "en"
LANGUAGES = [("pa", _("Punjabi")), ("hi", _("Hindi")), ("en", _("English"))]
LANGUAGE_COOKIE_NAME = "ftm_lang"
LANGUAGE_COOKIE_AGE = 60 * 60 * 24 * 365
LOCALE_PATHS = [BASE_DIR / "locale"]
USE_I18N = True
TIME_ZONE = "Asia/Kolkata"   # display zone; all stored timestamps are UTC timestamptz
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["apps.api.authentication.SupabaseJWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["apps.api.permissions.IsActiveAppUser"],
    "UNAUTHENTICATED_USER": None,
    "DEFAULT_THROTTLE_CLASSES": [],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "EXCEPTION_HANDLER": "apps.api.errors.exception_handler",
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
