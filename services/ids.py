import secrets
import uuid
from datetime import datetime, timezone


def new_id() -> uuid.UUID:
    return uuid.uuid4()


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
