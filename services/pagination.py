"""Centralized pagination parameter parsing and service-layer clamping."""
from __future__ import annotations

import re

from django.utils.translation import gettext as _

from services.errors import ValidationFailed

_INT_RE = re.compile(r"^[+-]?\d+$")


def _parse_int_field(raw, field_name: str, default: int, min_val: int, max_val: int, errors: dict) -> int:
    if raw is None or raw == "":
        return default
    if isinstance(raw, bool):
        errors[field_name] = [_("Must be a valid integer.")]
        return default
    text = str(raw).strip()
    if not text:
        return default
    if not _INT_RE.match(text):
        errors[field_name] = [_("Must be a valid integer.")]
        return default
    value = int(text)
    if value < min_val or value > max_val:
        errors[field_name] = [_("Must be between %(min)s and %(max)s.") % {"min": min_val, "max": max_val}]
        return default
    return value


def parse_pagination(
    params,
    *,
    default_limit: int = 20,
    max_limit: int = 100,
    default_offset: int = 0,
    max_offset: int = 100_000,
) -> tuple[int, int]:
    """Validate and parse query-string `limit` and `offset` safely (HTTP 400 on invalid input)."""
    errors: dict[str, list[str]] = {}
    limit = _parse_int_field(params.get("limit"), "limit", default_limit, 1, max_limit, errors)
    offset = _parse_int_field(params.get("offset"), "offset", default_offset, 0, max_offset, errors)
    if errors:
        raise ValidationFailed(_("Invalid pagination parameters."), errors)
    return limit, offset


def clamp_pagination(limit, offset=0, *, default_limit: int = 20, max_limit: int = 100) -> tuple[int, int]:
    """Safely coerce and bound `limit` and `offset` inside service helpers."""
    try:
        lim = default_limit if limit is None or isinstance(limit, bool) else int(limit)
    except (TypeError, ValueError):
        lim = default_limit
    try:
        off = 0 if offset is None or isinstance(offset, bool) else int(offset)
    except (TypeError, ValueError):
        off = 0
    return max(1, min(lim, max_limit)), max(0, off)
