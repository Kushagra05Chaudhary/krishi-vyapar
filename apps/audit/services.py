"""Append-only audit trail (FR-082, NFR-SEC-011)."""
from __future__ import annotations

from datetime import date

from services import db
from services.pagination import clamp_pagination

_SENSITIVE = {
    "password",
    "new_password",
    "token",
    "access_token",
    "refresh_token",
    "password_hash",
    "secret",
    "api_key",
    "apikey",
    "jwt",
    "authorization",
}


def _strip_sensitive(details: dict | None) -> dict:
    if not isinstance(details, dict):
        return {}
    clean = {}
    for k, v in details.items():
        if str(k).lower() in _SENSITIVE:
            continue
        clean[k] = _strip_sensitive(v) if isinstance(v, dict) else v
    return clean


def record(actor_uid, action, entity_type, entity_id="", details=None, on_behalf_of=None):
    clean = _strip_sensitive(details)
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


def list_events(
    limit=50,
    offset=0,
    entity_type=None,
    *,
    actor="",
    action="",
    entity_id="",
    date_from="",
    date_to="",
    q="",
):
    lim, off = clamp_pagination(limit, offset, default_limit=50, max_limit=100)
    sql = [
        """SELECT a.*, au.username AS actor_username, au.display_name AS actor_name
           FROM app.audit_events a
           LEFT JOIN app.users au ON au.uid = a.actor_uid
           WHERE true"""
    ]
    params = []
    if (entity_type or "").strip():
        sql.append("AND a.entity_type = %s")
        params.append(entity_type.strip())
    if (actor or "").strip():
        like_actor = f"%{actor.strip()}%"
        sql.append("AND (COALESCE(au.username, '') ILIKE %s OR COALESCE(a.actor_uid::text, '') ILIKE %s)")
        params.extend([like_actor, like_actor])
    if (action or "").strip():
        sql.append("AND a.action ILIKE %s")
        params.append(f"%{action.strip()}%")
    if (entity_id or "").strip():
        sql.append("AND a.entity_id ILIKE %s")
        params.append(f"%{entity_id.strip()}%")
    if (q or "").strip():
        sql.append("AND a.details::text ILIKE %s")
        params.append(f"%{q.strip()}%")
    for val, op in ((date_from, ">="), (date_to, "<=")):
        if (val or "").strip():
            try:
                parsed = date.fromisoformat(str(val).strip())
                sql.append(f"AND a.created_at::date {op} %s")
                params.append(parsed)
            except ValueError:
                pass
    sql.append("ORDER BY a.id DESC LIMIT %s OFFSET %s")
    params.extend([lim, off])
    rows = db.fetch_all(" ".join(sql), params)
    for r in rows:
        r["details"] = _strip_sensitive(r.get("details"))
    return rows
