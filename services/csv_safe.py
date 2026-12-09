"""CSV spreadsheet formula injection neutralization helpers."""
from __future__ import annotations

from decimal import Decimal

_FORMULA_PREFIXES = ("=", "+", "-", "@")
_LEADING_CONTROL_CHARS = ("\t", "\r", "\n")


def sanitize_csv_cell(value) -> str:
    """Neutralize spreadsheet formula triggers while preserving numbers and plain text."""
    if value is None:
        return ""
    if isinstance(value, (int, float, Decimal)) and not isinstance(value, bool):
        return str(value)
    text = str(value)
    if not text:
        return ""
    stripped = text.lstrip(" \t\r\n\v\f\x00")
    if text[0] in _LEADING_CONTROL_CHARS or (stripped and stripped[0] in _FORMULA_PREFIXES):
        return f"'{text}"
    return text


def sanitize_csv_row(row) -> list[str]:
    """Sanitize all cells in an exported CSV row."""
    return [sanitize_csv_cell(v) for v in row]
