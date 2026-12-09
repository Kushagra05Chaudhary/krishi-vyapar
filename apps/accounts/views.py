import json

from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import translation
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from apps.accounts import roles
from apps.accounts import services as accounts
from apps.accounts.decorators import login_required_app
from apps.accounts.middleware import clear_session, set_session
from apps.core.middleware import set_language_cookie
from services import auth
from services.client_ip import get_client_ip
from services.errors import DomainError


def register_view(request):
    if getattr(request, "app_user", None):
        return redirect("/dashboard/")
    role_choices = [(r, roles.ROLE_LABELS[r]) for r in roles.SELF_REGISTER_ROLES]
    preselect = request.GET.get("role", roles.FARMER)
    if preselect not in roles.SELF_REGISTER_ROLES:
        preselect = roles.FARMER
    errors = {}
    form_data = {"role": preselect, "language": translation.get_language() or "en"}
    if request.method == "POST":
        form_data = request.POST
        try:
            user = accounts.register(
                email=request.POST.get("email"),
                username=request.POST.get("username"),
                password=request.POST.get("password"),
                display_name=request.POST.get("display_name"),
                role=request.POST.get("role"),
                language=request.POST.get("language") or translation.get_language(),
                consent_terms=bool(request.POST.get("consent_terms")),
                consent_privacy=bool(request.POST.get("consent_privacy")),
            )
            # Sign in automatically after successful registration
            _u, sess = accounts.login(user["email"], request.POST.get("password"), ip=get_client_ip(request))
            set_session(request, sess)
            messages.success(request, _("Account created. Please complete your profile."))
            return redirect("/dashboard/")
        except DomainError as exc:
            errors = exc.errors
            messages.error(request, exc.message)
        except (auth.AuthError, auth.AuthUnavailable) as exc:
            messages.error(request, str(exc) or _("Registration is temporarily unavailable. Please try again."))
    return render(
        request,
        "auth/register.html",
        {"role_choices": role_choices, "form_data": form_data, "errors": errors},
    )


def login_view(request):
    if getattr(request, "app_user", None):
        return redirect("/dashboard/")
    next_url = request.GET.get("next") or request.POST.get("next") or "/dashboard/"
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        next_url = "/dashboard/"
    if request.method == "POST":
        identifier = request.POST.get("identifier", "")
        password = request.POST.get("password", "")
        try:
            user, sess = accounts.login(identifier, password, ip=get_client_ip(request))
            set_session(request, sess)
            resp = redirect(next_url)
            set_language_cookie(resp, user["preferred_language"])
            return resp
        except (auth.AuthError, auth.AuthUnavailable) as exc:
            messages.error(request, str(exc) or _("Authentication service temporarily unavailable."))
    return render(request, "auth/login.html", {"next_url": next_url})


def recover_view(request):
    if getattr(request, "app_user", None):
        return redirect("/dashboard/")
    if request.method == "POST":
        identifier = request.POST.get("identifier", "")
        try:
            accounts.request_password_reset(identifier, ip=get_client_ip(request))
            messages.success(
                request,
                _("If an active account matches, password recovery instructions have been sent."),
            )
            return redirect("/auth/login/")
        except (auth.AuthError, auth.AuthUnavailable) as exc:
            messages.error(request, str(exc) or _("Password recovery is temporarily unavailable."))
    return render(request, "auth/recover.html")


def _no_store_response(resp):
    resp["Cache-Control"] = "no-store"
    resp["Referrer-Policy"] = "no-referrer"
    return resp


def reset_password_view(request):
    if request.method == "POST":
        is_json = (request.content_type or "").split(";")[0].strip().lower() == "application/json"
        if is_json:
            try:
                payload = json.loads((request.body or b"{}").decode("utf-8"))
            except (UnicodeDecodeError, ValueError):
                return _no_store_response(
                    JsonResponse({"ok": False, "error": _("Invalid request payload.")}, status=400)
                )
            if not isinstance(payload, dict):
                return _no_store_response(
                    JsonResponse({"ok": False, "error": _("Invalid request payload.")}, status=400)
                )
        else:
            payload = request.POST

        try:
            accounts.complete_password_reset(
                recovery_token=payload.get("recovery_token"),
                new_password=payload.get("new_password"),
                confirm_password=payload.get("confirm_password"),
                ip=get_client_ip(request),
            )
            clear_session(request)
            request.session.flush()
            messages.success(request, _("Your password has been updated. Please sign in with your new password."))
            if is_json:
                return _no_store_response(JsonResponse({"ok": True, "redirect": "/auth/login/"}))
            return _no_store_response(redirect("/auth/login/"))
        except DomainError as exc:
            if is_json:
                return _no_store_response(
                    JsonResponse({"ok": False, "error": str(exc.message), "fields": exc.errors}, status=exc.status)
                )
            messages.error(request, exc.message)
            return _no_store_response(render(request, "auth/reset_password.html", status=exc.status))
        except auth.AuthError as exc:
            msg = str(exc) or _("Invalid or expired recovery link.")
            if is_json:
                return _no_store_response(JsonResponse({"ok": False, "error": msg}, status=401))
            messages.error(request, msg)
            return _no_store_response(render(request, "auth/reset_password.html", status=401))
        except auth.AuthUnavailable:
            msg = _("Password recovery service is temporarily unavailable. Please try again.")
            if is_json:
                return _no_store_response(JsonResponse({"ok": False, "error": msg}, status=503))
            messages.error(request, msg)
            return _no_store_response(render(request, "auth/reset_password.html", status=503))

    return _no_store_response(render(request, "auth/reset_password.html"))


@require_POST
def logout_view(request):
    user = getattr(request, "app_user", None)
    token = getattr(request, "access_token", None)
    lang = (user or {}).get("preferred_language") or translation.get_language() or "en"
    accounts.logout(user, token)
    clear_session(request)
    request.session.flush()
    messages.info(request, _("You have been signed out."))
    resp = redirect("/")
    set_language_cookie(resp, lang)
    return resp


@login_required_app
def account_view(request):
    user = request.app_user
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "language":
                lang = request.POST.get("language", "en")
                accounts.set_language(user, lang)
                messages.success(request, _("Language preference saved."))
                resp = redirect("/account/")
                set_language_cookie(resp, lang)
                return resp
            if action in ("correction", "closure"):
                accounts.create_data_request(user, action, request.POST.get("details"))
                messages.success(request, _("Your request has been logged for staff review."))
                return redirect("/account/")
        except DomainError as exc:
            messages.error(request, exc.message)
    consents = accounts.list_consents(user["uid"])
    return render(request, "auth/account.html", {"consents": consents})
