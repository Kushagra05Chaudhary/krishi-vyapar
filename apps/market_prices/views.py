from django.shortcuts import render

from apps.catalog import services as catalog
from apps.market_prices import services as prices


def price_search(request):
    filters = {k: request.GET.get(k, "") for k in ("q", "crop_id", "market_id", "variety_id", "grade_id", "date_from", "date_to")}
    rows = prices.search_prices(filters, limit=50)
    has_demo = any(r["is_demo"] for r in rows)
    return render(
        request,
        "market_prices/search.html",
        {
            "filters": filters,
            "prices": rows,
            "has_demo": has_demo,
            "crops": catalog.crops(),
            "markets": catalog.markets(),
            "varieties": catalog.varieties(),
            "grades": catalog.grades(),
        },
    )
