from pathlib import Path

from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from apps.accounts import roles
from apps.accounts import services as accounts
from apps.accounts.decorators import login_required_app
from apps.catalog import services as catalog

SUPPORTED = {code for code, _ in settings.LANGUAGES}


@require_GET
def landing(request):
    crops = catalog.crops()[:8]
    return render(request, "public/landing.html", {"crops": crops})


@require_POST
def set_language(request):
    lang = request.POST.get("language", "en")
    if lang not in SUPPORTED:
        lang = "en"
    if getattr(request, "app_user", None):
        accounts.set_language(request.app_user, lang)
    next_url = request.POST.get("next") or request.META.get("HTTP_REFERER") or "/"
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        next_url = "/"
    response = redirect(next_url)
    response.set_cookie(
        settings.LANGUAGE_COOKIE_NAME,
        lang,
        max_age=settings.LANGUAGE_COOKIE_AGE,
        samesite="Lax",
        httponly=False,
    )
    return response


@require_GET
def help_page(request):
    return render(request, "public/help.html")


@require_GET
def privacy_page(request):
    return render(request, "public/privacy.html")


@require_GET
def terms_page(request):
    return render(request, "public/terms.html")


@require_GET
def service_worker(request):
    sw_path = Path(settings.BASE_DIR) / "static" / "js" / "sw.js"
    resp = HttpResponse(sw_path.read_text(encoding="utf-8"), content_type="application/javascript")
    resp["Service-Worker-Allowed"] = "/"
    resp["Cache-Control"] = "no-cache"
    return resp


@login_required_app
def dashboard_redirect(request):
    role = request.app_user["role"]
    if role == roles.FARMER:
        return redirect("/farmer/dashboard/")
    if role == roles.BUYER:
        return redirect("/buyer/dashboard/")
    if role == roles.FPO:
        return redirect("/fpo/dashboard/")
    if role == roles.TRANSPORTER:
        return redirect("/transporter/dashboard/")
    if role == roles.FACILITATOR:
        return redirect("/facilitator/dashboard/")
    return redirect("/staff/")
