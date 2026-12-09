import secrets
import uuid
from datetime import datetime, timezone

from django.utils.translation import gettext as _

from services.errors import ValidationFailed


def new_id() -> uuid.UUID:
    return uuid.uuid4()


def parse_uuid(value, field_name: str = "id") -> str:
    """Validate a UUID (uuid.UUID or string) before SQL execution; raise HTTP 400 on invalid input."""
    if isinstance(value, uuid.UUID):
        return str(value)
    if not isinstance(value, str):
        raise ValidationFailed(_("Invalid identifier."), {field_name: [_("Invalid UUID.")]})
    raw = value.strip()
    if not raw:
        raise ValidationFailed(_("Invalid identifier."), {field_name: [_("Invalid UUID.")]})
    try:
        return str(uuid.UUID(raw))
    except (ValueError, AttributeError) as exc:
        raise ValidationFailed(_("Invalid identifier."), {field_name: [_("Invalid UUID.")]}) from exc


def order_reference() -> str:
    """Human-readable unique order reference, e.g. FTM-20261201-7K3QX9."""
    alphabet = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
    suffix = "".join(secrets.choice(alphabet) for _ in range(6))
    return f"FTM-{datetime.now(timezone.utc):%Y%m%d}-{suffix}"


def idempotency_key(value: str | None) -> str:
    """Use a client-supplied key if well-formed, else a fresh one."""
    if value and 8 <= len(value) <= 100 and all(c.isalnum() or c in "-_" for c in value):
        return value
    return secrets.token_urlsafe(24)
