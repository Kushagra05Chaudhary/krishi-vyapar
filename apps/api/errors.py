from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_handler

from services.auth import AuthError, AuthUnavailable
from services.db import DatabaseUnavailable
from services.errors import DomainError


def exception_handler(exc, context):
    if isinstance(exc, DomainError):
        return Response(
            {"error": {"code": exc.code, "message": str(exc.message), "fields": exc.errors}},
            status=exc.status,
        )
    if isinstance(exc, AuthError):
        return Response({"error": {"code": "auth_failed", "message": str(exc)}}, status=401)
    if isinstance(exc, (DatabaseUnavailable, AuthUnavailable)):
        return Response(
            {"error": {"code": "service_unavailable", "message": "Service temporarily unavailable."}},
            status=503,
        )
    resp = drf_handler(exc, context)
    if resp is not None and isinstance(resp.data, dict) and "error" not in resp.data:
        resp.data = {"error": {"code": "api_error", "message": str(resp.data.get("detail", "Request error")), "fields": resp.data}}
    return resp
