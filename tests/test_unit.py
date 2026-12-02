from datetime import date, timedelta
from decimal import Decimal

import pytest

from apps.listings import services as listings
from apps.market_prices import services as prices
from apps.notifications import services as notifications
from apps.orders import services as orders
from services.money import MoneyError, format_paise, offer_economics, parse_quantity, parse_rupees


def test_money_parsing_and_formatting():
    assert parse_rupees("1,250.50") == 125050
    assert parse_rupees("0") == 0
    assert format_paise(125050) == "₹1,250.50"
    assert format_paise(123456789) == "₹12,34,567.89"
    assert format_paise(None) == "—"
    with pytest.raises(MoneyError):
        parse_rupees("-10")
    with pytest.raises(MoneyError):
        parse_rupees("10.123")


def test_quantity_validation():
    assert parse_quantity("25.5") == Decimal("25.5")
    with pytest.raises(MoneyError):
        parse_quantity("0")
    with pytest.raises(MoneyError):
        parse_quantity("-5")
    with pytest.raises(MoneyError):
        parse_quantity("1.1234")


def test_offer_economics_deductions_visibility():
    econ_buyer_pays = offer_economics(
        {
            "quantity": "10",
            "rate_paise": 250000,
            "transport_payer": "buyer",
            "transport_cost_paise": 50000,
            "commission_paise": 10000,
            "other_deductions_paise": 5000,
        }
    )
    assert econ_buyer_pays["gross_paise"] == 2500000
    assert econ_buyer_pays["farmer_transport_paise"] == 0
    assert econ_buyer_pays["total_deductions_paise"] == 15000
    assert econ_buyer_pays["net_paise"] == 2485000

    econ_farmer_pays = offer_economics(
        {
            "quantity": "10",
            "rate_paise": 250000,
            "transport_payer": "farmer",
            "transport_cost_paise": 50000,
            "commission_paise": 10000,
            "other_deductions_paise": 5000,
        }
    )
    assert econ_farmer_pays["farmer_transport_paise"] == 50000
    assert econ_farmer_pays["net_paise"] == 2435000


def test_state_transition_tables():
    assert listings.can_transition("draft", "active")
    assert listings.can_transition("active", "paused")
    assert not listings.can_transition("sold", "active")
    assert listings.can_transition("active", "rejected", moderator=True)
    assert "scheduled" in orders.ORDER_TRANSITIONS["confirmed"]
    assert "completed" not in orders.ORDER_TRANSITIONS["confirmed"]


def test_price_freshness_levels():
    today = date.today()
    assert prices.freshness(today - timedelta(days=1), today) == "fresh"
    assert prices.freshness(today - timedelta(days=7), today) == "aging"
    assert prices.freshness(today - timedelta(days=20), today) == "stale"


def test_notification_sanitisation_and_i18n():
    clean = notifications.sanitise_params({"crop": "Wheat", "phone": "9999999999", "ref": "FTM-1"})
    assert "phone" not in clean
    msg_hi = notifications.render({"kind": "offer.new", "params": {"crop": "गेहूं"}}, language="hi")
    msg_pa = notifications.render({"kind": "offer.new", "params": {"crop": "ਕਣਕ"}}, language="pa")
    assert "गेहूं" in msg_hi
    assert "ਕਣਕ" in msg_pa
