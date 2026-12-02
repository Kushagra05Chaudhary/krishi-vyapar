from functools import wraps

from django.contrib import messages
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _

from apps.accounts import roles


def login_required_app(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not getattr(request, "app_user", None):
            if getattr(request, "session_expired", False):
                messages.warning(request, _("Your session expired. Please sign in again."))
            return redirect(f"/auth/login/?next={request.path}")
        return view_func(request, *args, **kwargs)

    return _wrapped


def role_required(*allowed_roles):
    def decorator(view_func):
        @wraps(view_func)
        @login_required_app
        def _wrapped(request, *args, **kwargs):
            if request.app_user["role"] not in allowed_roles:
                return HttpResponseForbidden(render(request, "errors/403.html").content)
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator


def perm_required(perm):
    def decorator(view_func):
        @wraps(view_func)
        @login_required_app
        def _wrapped(request, *args, **kwargs):
            if not roles.has_perm(request.app_user, perm):
                return HttpResponseForbidden(render(request, "errors/403.html").content)
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator
