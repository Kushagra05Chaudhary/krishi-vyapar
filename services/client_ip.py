"""Secure client IP extraction and normalization for login throttling."""
from __future__ import annotations

import ipaddress

from django.conf import settings

DEFAULT_CLIENT_IP = "0.0.0.0"


def parse_ip(raw: str | None) -> str | None:
    """Validate and canonicalize an IPv4 or IPv6 address; return None if invalid."""
    if not raw or not isinstance(raw, str):
        return None
    candidate = raw.strip()
    if not candidate:
        return None
    try:
        ip_obj = ipaddress.ip_address(candidate)
    except ValueError:
        return None
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped is not None:
        ip_obj = ip_obj.ipv4_mapped
    return str(ip_obj)


def normalize_ip(raw: str | None) -> str:
    """Return a canonical IP string or the safe fallback address."""
    return parse_ip(raw) or DEFAULT_CLIENT_IP


def _extract_from_header(raw: str | None) -> str | None:
    """Extract only the rightmost entry from a trusted forwarding header."""
    if not raw or not isinstance(raw, str):
        return None
    rightmost = raw.split(",")[-1].strip()
    return parse_ip(rightmost)


def get_client_ip(request) -> str:
    """Resolve client IP from explicitly trusted infrastructure headers or REMOTE_ADDR."""
    meta = getattr(request, "META", None) or {}
    for header_name in getattr(settings, "TRUSTED_CLIENT_IP_HEADERS", ()):
        parsed = _extract_from_header(meta.get(header_name))
        if parsed is not None:
            return parsed
    return parse_ip(meta.get("REMOTE_ADDR")) or DEFAULT_CLIENT_IP
