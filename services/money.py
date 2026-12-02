"""Money and quantity helpers. Money is integer paise (minor units) + 'INR'. Never floats."""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CURRENCY = "INR"
MAX_PAISE = 10**13  # 10 billion rupees sanity cap


class MoneyError(ValueError):
    pass


def parse_rupees(value) -> int:
    """'1,250.50' -> 125050 paise. Rejects negatives, NaN, > 2 decimals."""
    if value is None or str(value).strip() == "":
        raise MoneyError("amount required")
    text = str(value).replace(",", "").strip()
    try:
        d = Decimal(text)
    except InvalidOperation as exc:
        raise MoneyError("invalid amount") from exc
    if not d.is_finite() or d < 0:
        raise MoneyError("invalid amount")
    if d.as_tuple().exponent < -2:
        raise MoneyError("at most 2 decimal places")
    paise = int((d * 100).to_integral_value(ROUND_HALF_UP))
    if paise > MAX_PAISE:
        raise MoneyError("amount too large")
    return paise


def format_paise(paise: int | None) -> str:
    if paise is None:
        return "—"
    sign = "-" if paise < 0 else ""
    paise = abs(int(paise))
    rupees, p = divmod(paise, 100)
    # Indian digit grouping: 12,34,567.89
    s = str(rupees)
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        s = ",".join(groups + [tail])
    return f"{sign}₹{s}.{p:02d}"


def parse_quantity(value, max_value=Decimal("1000000")) -> Decimal:
    """Validated decimal quantity, > 0, at most 3 decimals."""
    try:
        d = Decimal(str(value).strip())
    except (InvalidOperation, AttributeError) as exc:
        raise MoneyError("invalid quantity") from exc
    if not d.is_finite() or d <= 0 or d > max_value:
        raise MoneyError("quantity must be positive")
    if d.as_tuple().exponent < -3:
        raise MoneyError("at most 3 decimal places")
    return d


def gross_paise(rate_paise: int, quantity: Decimal) -> int:
    return int((Decimal(rate_paise) * Decimal(quantity)).to_integral_value(ROUND_HALF_UP))


def offer_economics(terms: dict) -> dict:
    """Estimated farmer net proceeds for an offer version (FR-049, FR-050).

    Rate is per `rate_unit_id`; quantity must already be expressed in the same unit.
    Transport cost reduces the farmer's net only when the farmer pays it.
    """
    qty = Decimal(str(terms["quantity"]))
    gross = gross_paise(int(terms["rate_paise"]), qty)
    transport = int(terms.get("transport_cost_paise") or 0)
    farmer_transport = transport if terms.get("transport_payer") == "farmer" else 0
    commission = int(terms.get("commission_paise") or 0)
    other = int(terms.get("other_deductions_paise") or 0)
    deductions = farmer_transport + commission + other
    return {
        "gross_paise": gross,
        "farmer_transport_paise": farmer_transport,
        "commission_paise": commission,
        "other_deductions_paise": other,
        "total_deductions_paise": deductions,
        "net_paise": gross - deductions,
    }
