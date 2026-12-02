from .base import *  # noqa: F401,F403

DEBUG = False
SECRET_KEY = "test-only-secret-key"
AUTH_PROVIDER = "local"
LOCAL_AUTH_JWT_SECRET = "test-only-local-jwt-secret-32-bytes-long!!"
ALLOWED_HOSTS = ["testserver", "localhost"]
STORAGES = {"staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}}
