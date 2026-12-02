from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401,F403

DEBUG = False
if not SECRET_KEY:  # noqa: F405
    raise ImproperlyConfigured("DJANGO_SECRET_KEY is required in production")
if AUTH_PROVIDER != "supabase":  # noqa: F405
    raise ImproperlyConfigured("Production must use AUTH_PROVIDER=supabase (local provider is dev/test only)")
for _name in ("APP_DATABASE_URL", "SUPABASE_URL", "SUPABASE_ANON_KEY"):
    if not globals().get(_name):
        raise ImproperlyConfigured(f"{_name} is required in production")

SECURE_SSL_REDIRECT = False  # Vercel terminates TLS and always serves HTTPS
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30
WHITENOISE_USE_FINDERS = True
STORAGES = {"staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"}}
