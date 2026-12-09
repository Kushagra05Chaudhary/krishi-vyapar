from urllib.parse import urlparse

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401,F403

DEBUG = False
if not SECRET_KEY or len(SECRET_KEY) < 32:  # noqa: F405
    raise ImproperlyConfigured("DJANGO_SECRET_KEY must be at least 32 characters in production")
if AUTH_PROVIDER != "supabase":  # noqa: F405
    raise ImproperlyConfigured("Production must use AUTH_PROVIDER=supabase (local provider is dev/test only)")
for _name in ("APP_DATABASE_URL", "SUPABASE_URL", "SUPABASE_ANON_KEY"):
    if not globals().get(_name):
        raise ImproperlyConfigured(f"{_name} is required in production")
if not ALLOWED_HOSTS or any(h == "*" or h.startswith(".") for h in ALLOWED_HOSTS):  # noqa: F405
    raise ImproperlyConfigured(
        "DJANGO_ALLOWED_HOSTS must list explicit hostnames in production (no '*' or leading-dot wildcards)"
    )
if not CSRF_TRUSTED_ORIGINS:  # noqa: F405
    raise ImproperlyConfigured("DJANGO_CSRF_TRUSTED_ORIGINS is required in production")
for _origin in CSRF_TRUSTED_ORIGINS:  # noqa: F405
    _parsed = urlparse(_origin)
    if (
        _parsed.scheme != "https"
        or not _parsed.netloc
        or not _parsed.hostname
        or "*" in _parsed.netloc
        or _parsed.username is not None
        or _parsed.password is not None
        or _parsed.path != ""
        or _parsed.params
        or _parsed.query
        or _parsed.fragment
    ):
        raise ImproperlyConfigured(
            "DJANGO_CSRF_TRUSTED_ORIGINS must contain valid https:// origins without paths or trailing slashes (e.g. https://example.com)"
        )

SECURE_SSL_REDIRECT = False  # Vercel terminates TLS and always serves HTTPS
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
LANGUAGE_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
WHITENOISE_USE_FINDERS = True
STORAGES = {"staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"}}
# Vercel Edge Network populates and overwrites x-vercel-forwarded-for and x-real-ip.
# Never trust client-supplied X-Forwarded-For headers.
TRUSTED_CLIENT_IP_HEADERS = ("HTTP_X_VERCEL_FORWARDED_FOR", "HTTP_X_REAL_IP")
