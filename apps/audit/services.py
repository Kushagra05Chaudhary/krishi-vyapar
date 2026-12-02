"""Append-only audit trail (FR-082, NFR-SEC-011)."""
from services import db

_SENSITIVE = {"password", "token", "access_token", "refresh_token", "password_hash"}


def record(actor_uid, action, entity_type, entity_id="", details=None, on_behalf_of=None):
    clean = {k: v for k, v in (details or {}).items() if k not in _SENSITIVE}
    db.execute(
        """INSERT INTO app.audit_events (actor_uid, action, entity_type, entity_id, on_behalf_of, details)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (actor_uid, action, entity_type, str(entity_id or ""), on_behalf_of, db.json(_jsonable(clean))),
    )


def _jsonable(d):
    out = {}
    for k, v in d.items():
        out[k] = v if isinstance(v, (str, int, float, bool, type(None), list, dict)) else str(v)
    return out


def list_events(limit=50, offset=0, entity_type=None):
    if entity_type:
        return db.fetch_all("""SELECT * FROM app.audit_events WHERE entity_type = %s
                               ORDER BY id DESC LIMIT %s OFFSET %s""", (entity_type, limit, offset))
    return db.fetch_all("SELECT * FROM app.audit_events ORDER BY id DESC LIMIT %s OFFSET %s", (limit, offset))
