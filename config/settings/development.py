from .base import *  # noqa: F401,F403
from .base import env

DEBUG = True
SECRET_KEY = SECRET_KEY or "dev-only-insecure-key-change-me"  # noqa: F405
AUTH_PROVIDER = env("AUTH_PROVIDER", "local")
LOCAL_AUTH_JWT_SECRET = LOCAL_AUTH_JWT_SECRET or "dev-only-local-jwt-secret-not-for-production-use"  # noqa: F405
