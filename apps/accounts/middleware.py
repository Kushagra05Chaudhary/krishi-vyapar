"""Session authentication middleware using Supabase JWTs stored in signed HttpOnly session cookies."""
import time

from django.conf import settings
from django.utils import translation

from apps.accounts import services as accounts
from apps.core.middleware import render_service_unavailable
from services import auth
from services.db import DatabaseUnavailable


class AppUser(dict):
    """Dict-like user object compatible with Django/DRF `request.user` checks."""

    is_authenticated = True
    is_anonymous = False

    @property
    def pk(self):
        return self.get("uid")


def clear_session(request):
    for key in ("access_token", "refresh_token", "expires_at"):
        request.session.pop(key, None)


def set_session(request, session: auth.Session):
    request.session["access_token"] = session.access_token
    request.session["refresh_token"] = session.refresh_token
    request.session["expires_at"] = session.expires_at


class SupabaseSessionMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.app_user = None
        request.access_token = None
        token = request.session.get("access_token")
        refresh_token = request.session.get("refresh_token")

        if token:
            try:
                claims = None
                try:
                    claims = auth.provider().verify(token)
                except auth.AuthError:
                    if refresh_token:
                        try:
                            new_sess = auth.provider().refresh(refresh_token)
                            set_session(request, new_sess)
                            token = new_sess.access_token
                            claims = auth.provider().verify(token)
                        except auth.AuthError:
                            clear_session(request)
                            request.session_expired = True
                    else:
                        clear_session(request)
                        request.session_expired = True

                if claims:
                    # Proactively refresh if < 2 min remaining
                    if refresh_token and claims.exp - int(time.time()) < 120:
                        try:
                            new_sess = auth.provider().refresh(refresh_token)
                            set_session(request, new_sess)
                            token = new_sess.access_token
                        except auth.AuthError:
                            pass
                    row = accounts.get_user(claims.uid)
                    if row and row["account_status"] == "active":
                        request.app_user = AppUser(row)
                        request.access_token = token
                        lang = row.get("preferred_language")
                        if lang in {c for c, _ in settings.LANGUAGES} and not request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME):
                            translation.activate(lang)
                            request.LANGUAGE_CODE = lang
                    else:
                        clear_session(request)
                        request.session_expired = True
            except (DatabaseUnavailable, auth.AuthUnavailable):
                return render_service_unavailable(request)

        return self.get_response(request)
