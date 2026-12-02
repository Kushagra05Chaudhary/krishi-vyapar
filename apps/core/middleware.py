"""Core middleware: language persistence + browser suggestion, and 503 service-unavailable fallback."""
from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import translation

from services.auth import AuthUnavailable
from services.db import DatabaseUnavailable

SUPPORTED = {code for code, _label in settings.LANGUAGES}


def _accept_language_suggestion(header: str) -> str | None:
    if not header:
        return None
    for part in header.split(","):
        code = part.split(";")[0].strip().lower().split("-")[0]
        if code in SUPPORTED:
            return code
    return None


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
                response.set_cookie(
                    settings.LANGUAGE_COOKIE_NAME,
                    prof_lang,
                    max_age=settings.LANGUAGE_COOKIE_AGE,
                    samesite="Lax",
                    httponly=False,
                )
        return response


class ServiceUnavailableMiddleware:
    """Catch database or auth outages cleanly with a translated 503 response (NFR-AVL-001)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_exception(self, request, exception):
        if isinstance(exception, (DatabaseUnavailable, AuthUnavailable)):
            if request.path.startswith("/api/"):
                return JsonResponse(
                    {"error": {"code": "service_unavailable", "message": "Service temporarily unavailable. Please retry shortly."}},
                    status=503,
                )
            return render(request, "errors/503.html", status=503)
        return None
