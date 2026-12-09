"""Web Push endpoint URL validation and SSRF defense helpers."""
from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

from django.conf import settings
from django.utils.translation import gettext as _

from services.errors import ValidationFailed

_BLOCKED_HOSTNAMES = {"localhost", "localhost.localdomain", "metadata.google.internal"}
_BLOCKED_SUFFIXES = (".localhost", ".local", ".internal", ".arpa")


def is_public_ip(ip_str: str) -> bool:
    """Return True strictly for globally routable unicast IPv4/IPv6 addresses."""
    try:
        ip_obj = ipaddress.ip_address(ip_str)
    except ValueError:
        return False
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped is not None:
        ip_obj = ip_obj.ipv4_mapped
    return bool(
        ip_obj.is_global
        and not (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_multicast
            or ip_obj.is_reserved
            or ip_obj.is_unspecified
        )
    )


def resolve_host_ips(hostname: str) -> list[str]:
    """Resolve hostname to unique IP strings via DNS, failing closed on error."""
    try:
        infos = socket.getaddrinfo(hostname, 443, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise ValidationFailed(_("Push endpoint host could not be resolved.")) from exc
    ips: list[str] = []
    for _fam, _type, _proto, _canon, sockaddr in infos:
        ip = sockaddr[0]
        if ip not in ips:
            ips.append(ip)
    if not ips:
        raise ValidationFailed(_("Push endpoint host resolved to no addresses."))
    return ips


def validate_push_endpoint(endpoint: str | None, *, resolve_dns: bool = True) -> tuple[str, list[str]]:
    """Validate an HTTPS Web Push endpoint and block private, loopback, metadata, or IP-literal targets."""
    if not endpoint or not isinstance(endpoint, str):
        raise ValidationFailed(_("Invalid push subscription endpoint."))
    cleaned = endpoint.strip()
    if len(cleaned) > 1000:
        raise ValidationFailed(_("Push subscription endpoint is too long."))

    parsed = urlparse(cleaned)
    if parsed.scheme.lower() != "https" or not parsed.netloc:
        raise ValidationFailed(_("Push endpoint must use HTTPS."))
    if parsed.username or parsed.password:
        raise ValidationFailed(_("Push endpoint must not contain embedded credentials."))
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValidationFailed(_("Invalid push endpoint port.")) from exc
    if port not in (None, 443):
        raise ValidationFailed(_("Push endpoint port must be 443."))

    hostname = (parsed.hostname or "").strip().lower().rstrip(".")
    if not hostname or len(hostname) > 253:
        raise ValidationFailed(_("Invalid push endpoint hostname."))
    if hostname in _BLOCKED_HOSTNAMES or any(hostname.endswith(sfx) for sfx in _BLOCKED_SUFFIXES):
        raise ValidationFailed(_("Push endpoint hostname is not permitted."))

    # Reject raw IPv4/IPv6 literals to block internal IPs & require public DNS hostnames
    try:
        ipaddress.ip_address(hostname)
        raise ValidationFailed(_("Push endpoint must use a public hostname, not an IP address."))
    except ValueError:
        pass

    allowed_suffixes = tuple(getattr(settings, "WEBPUSH_ALLOWED_HOST_SUFFIXES", ()))
    if allowed_suffixes and not any(hostname == s or hostname.endswith(f".{s.lstrip('.')}") for s in allowed_suffixes):
        raise ValidationFailed(_("Push endpoint host is not in the allowlist."))

    ips: list[str] = []
    if resolve_dns:
        ips = resolve_host_ips(hostname)
        if not all(is_public_ip(ip) for ip in ips):
            raise ValidationFailed(_("Push endpoint resolves to a non-public network address."))

    return cleaned, ips
