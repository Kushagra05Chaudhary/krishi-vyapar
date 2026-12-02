"""DRF JWT authentication verifying Supabase Auth (or local dev) access tokens (FR-008, FR-009)."""
from rest_framework import authentication, exceptions

from apps.accounts import services as accounts
from apps.accounts.middleware import AppUser
from services import auth


class SupabaseJWTAuthentication(authentication.BaseAuthentication):
    keyword = "Bearer"

    def authenticate(self, request):
        header = authentication.get_authorization_header(request).decode("utf-8")
        if not header:
            return None
        parts = header.split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            raise exceptions.AuthenticationFailed("Invalid Authorization header.")
        token = parts[1]
        try:
            claims = auth.provider().verify(token)
        except auth.AuthError as exc:
            raise exceptions.AuthenticationFailed(str(exc)) from exc

        user = accounts.get_user(claims.uid)
        if not user or user["account_status"] != "active":
            raise exceptions.AuthenticationFailed("Account is inactive or unavailable.")
        request.access_token = token
        return (AppUser(user), token)

    def authenticate_header(self, request):
        return 'Bearer realm="api"'
