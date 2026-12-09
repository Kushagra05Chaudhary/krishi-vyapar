"""Core middleware: security headers, language persistence + browser suggestion, and 503 outage fallback."""
from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import translation

from services.auth import AuthUnavailable
from services.db import DatabaseUnavailable

SUPPORTED = {code for code, _label in settings.LANGUAGES}


def set_language_cookie(response, lang: str) -> None:
    """Persist language preference cookie with consistent HttpOnly, SameSite, and Secure flags."""
    response.set_cookie(
        settings.LANGUAGE_COOKIE_NAME,
        lang,
        max_age=settings.LANGUAGE_COOKIE_AGE,
        samesite="Lax",
        httponly=True,
        secure=getattr(settings, "LANGUAGE_COOKIE_SECURE", getattr(settings, "SESSION_COOKIE_SECURE", False)),
    )


def _accept_language_suggestion(header: str) -> str | None:
    if not header:
        return None
    for part in header.split(","):
        code = part.split(";")[0].strip().lower().split("-")[0]
        if code in SUPPORTED:
            return code
    return None


class SecurityHeadersMiddleware:
    """Attach Content-Security-Policy and Permissions-Policy headers when configured."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        csp = getattr(settings, "CONTENT_SECURITY_POLICY", "")
        if csp and "Content-Security-Policy" not in response:
            response["Content-Security-Policy"] = csp
        perm_policy = getattr(settings, "PERMISSIONS_POLICY", "")
        if perm_policy and "Permissions-Policy" not in response:
            response["Permissions-Policy"] = perm_policy
        return response


class LanguageMiddleware:
    """Apply user profile language or cookie; suggest Accept-Language without forcing (FR-002..FR-004)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        cookie_lang = request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME)
        suggested = _accept_language_suggestion(request.META.get("HTTP_ACCEPT_LANGUAGE", ""))
        chosen = cookie_lang if cookie_lang in SUPPORTED else settings.LANGUAGE_CODE
        request.suggested_language = suggested if (not cookie_lang and suggested and suggested != chosen) else None

        translation.activate(chosen)
        request.LANGUAGE_CODE = chosen
        response = self.get_response(request)

        # If authenticated middleware updated language from user profile, keep it synced.
        if getattr(request, "app_user", None):
            prof_lang = request.app_user.get("preferred_language")
            if prof_lang in SUPPORTED and prof_lang != cookie_lang:
                set_language_cookie(response, prof_lang)
        return response


def render_service_unavailable(request):
    """Return a JSON or HTML 503 response without exposing internal details."""
    if request.path.startswith("/api/"):
        return JsonResponse(
            {"error": {"code": "service_unavailable", "message": "Service temporarily unavailable. Please retry shortly."}},
            status=503,
        )
    return render(request, "errors/503.html", status=503)


class ServiceUnavailableMiddleware:
    """Catch database or auth outages cleanly across views with 503 (NFR-AVL-001)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            return self.get_response(request)
        except (DatabaseUnavailable, AuthUnavailable):
            return render_service_unavailable(request)

    def process_exception(self, request, exception):
        if isinstance(exception, (DatabaseUnavailable, AuthUnavailable)):
            return render_service_unavailable(request)
        return None
