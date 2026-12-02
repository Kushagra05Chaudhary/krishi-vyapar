from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils import translation
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from apps.accounts import roles
from apps.accounts import services as accounts
from apps.accounts.decorators import login_required_app
from apps.accounts.middleware import clear_session, set_session
from services import auth
from services.errors import DomainError


def _client_ip(request):
    fwd = request.META.get("HTTP_X_FORWARDED_FOR")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "0.0.0.0")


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
            _u, sess = accounts.login(user["email"], request.POST.get("password"), ip=_client_ip(request))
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
            user, sess = accounts.login(identifier, password, ip=_client_ip(request))
            set_session(request, sess)
            resp = redirect(next_url)
            resp.set_cookie("ftm_lang", user["preferred_language"], max_age=60 * 60 * 24 * 365, samesite="Lax")
            return resp
        except (auth.AuthError, auth.AuthUnavailable) as exc:
            messages.error(request, str(exc) or _("Authentication service temporarily unavailable."))
    return render(request, "auth/login.html", {"next_url": next_url})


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
    resp.set_cookie("ftm_lang", lang, max_age=60 * 60 * 24 * 365, samesite="Lax")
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
                resp.set_cookie("ftm_lang", lang, max_age=60 * 60 * 24 * 365, samesite="Lax")
                return resp
            if action in ("correction", "closure"):
                accounts.create_data_request(user, action, request.POST.get("details"))
                messages.success(request, _("Your request has been logged for staff review."))
                return redirect("/account/")
        except DomainError as exc:
            messages.error(request, exc.message)
    consents = accounts.list_consents(user["uid"])
    return render(request, "auth/account.html", {"consents": consents})
