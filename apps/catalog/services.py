"""Crop, variety, unit, grade and market reference data (FR-027, FR-077)."""
from __future__ import annotations

import re

from django.utils import translation
from django.utils.translation import gettext as _

from apps.accounts import roles
from apps.audit import services as audit
from services import db
from services.errors import Forbidden, ValidationFailed

ID_RE = re.compile(r"^[a-z0-9_]{2,40}$")


def crops(active_only=True):
    sql = "SELECT * FROM app.crops" + (" WHERE active" if active_only else "") + " ORDER BY name_en LIMIT 500"
    return db.fetch_all(sql)


def crop(crop_id):
    return db.fetch_one("SELECT * FROM app.crops WHERE id = %s", (crop_id,))


def localized_name(row, lang=None):
    if not row:
        return ""
    lang = lang or translation.get_language() or "en"
    return row.get(f"name_{lang}") or row["name_en"]


def search_crops(q):
    """Match English/Hindi/Punjabi names and synonyms, case-insensitive (FR-027, 3.1.1)."""
    q = (q or "").strip()
    if not q:
        return []
    like = f"%{q}%"
    return db.fetch_all("""SELECT * FROM app.crops WHERE active AND (name_en ILIKE %s OR name_hi ILIKE %s
                           OR name_pa ILIKE %s OR synonyms ILIKE %s OR id ILIKE %s) ORDER BY name_en LIMIT 20""",
                        (like, like, like, like, like))


def resolve_crop_ids(q):
    return [c["id"] for c in search_crops(q)]


def units():
    return db.fetch_all("SELECT * FROM app.units ORDER BY kg_factor LIMIT 100")


def unit(unit_id):
    return db.fetch_one("SELECT * FROM app.units WHERE id = %s", (unit_id,))


def varieties(crop_id=None):
    if crop_id:
        return db.fetch_all("SELECT * FROM app.varieties WHERE crop_id = %s ORDER BY name LIMIT 200", (crop_id,))
    return db.fetch_all("SELECT * FROM app.varieties ORDER BY crop_id, name LIMIT 500")


def grades(crop_id=None):
    if crop_id:
        return db.fetch_all("""SELECT * FROM app.quality_grades WHERE crop_id = %s OR crop_id IS NULL
                               ORDER BY code LIMIT 100""", (crop_id,))
    return db.fetch_all("SELECT * FROM app.quality_grades ORDER BY code LIMIT 300")


def markets():
    return db.fetch_all("SELECT * FROM app.markets ORDER BY state, district, name LIMIT 500")


def market(market_id):
    return db.fetch_one("SELECT * FROM app.markets WHERE id = %s", (market_id,))


def _require(staff):
    if not roles.has_perm(staff, "reference.manage"):
        raise Forbidden(_("You do not have permission for this action."))


def upsert_crop(staff, *, id, name_en, name_hi="", name_pa="", synonyms="", active=True):
    _require(staff)
    if not ID_RE.match(id or "") or not (name_en or "").strip():
        raise ValidationFailed(_("Crop id (lowercase) and English name are required."))
    with db.transaction():
        db.execute("""INSERT INTO app.crops (id, name_en, name_hi, name_pa, synonyms, active)
                      VALUES (%s, %s, %s, %s, %s, %s)
                      ON CONFLICT (id) DO UPDATE SET name_en = EXCLUDED.name_en, name_hi = EXCLUDED.name_hi,
                        name_pa = EXCLUDED.name_pa, synonyms = EXCLUDED.synonyms, active = EXCLUDED.active""",
                   (id, name_en.strip(), name_hi.strip(), name_pa.strip(), synonyms.strip(), bool(active)))
        audit.record(staff["uid"], "reference.crop_upsert", "crop", id, {"name_en": name_en})


def upsert_unit(staff, *, id, name_en, kg_factor, name_hi="", name_pa=""):
    _require(staff)
    from decimal import Decimal, InvalidOperation
    try:
        factor = Decimal(str(kg_factor))
    except InvalidOperation:
        factor = Decimal(0)
    if not ID_RE.match(id or "") or not name_en or factor <= 0:
        raise ValidationFailed(_("Unit id, name and a positive kg factor are required."))
    with db.transaction():
        db.execute("""INSERT INTO app.units (id, name_en, name_hi, name_pa, kg_factor) VALUES (%s, %s, %s, %s, %s)
                      ON CONFLICT (id) DO UPDATE SET name_en = EXCLUDED.name_en, name_hi = EXCLUDED.name_hi,
                        name_pa = EXCLUDED.name_pa, kg_factor = EXCLUDED.kg_factor""",
                   (id, name_en, name_hi, name_pa, factor))
        audit.record(staff["uid"], "reference.unit_upsert", "unit", id)


def upsert_market(staff, *, id, name, district, state):
    _require(staff)
    if not ID_RE.match(id or "") or not name or not district or not state:
        raise ValidationFailed(_("Market id, name, district and state are required."))
    with db.transaction():
        db.execute("""INSERT INTO app.markets (id, name, district, state) VALUES (%s, %s, %s, %s)
                      ON CONFLICT (id) DO UPDATE SET name = EXCLUDED.name, district = EXCLUDED.district,
                        state = EXCLUDED.state""", (id, name, district, state))
        audit.record(staff["uid"], "reference.market_upsert", "market", id)


def upsert_variety(staff, *, id, crop_id, name):
    _require(staff)
    if not ID_RE.match(id or "") or not crop(crop_id) or not name:
        raise ValidationFailed(_("Variety id, valid crop and name are required."))
    with db.transaction():
        db.execute("""INSERT INTO app.varieties (id, crop_id, name) VALUES (%s, %s, %s)
                      ON CONFLICT (id) DO UPDATE SET crop_id = EXCLUDED.crop_id, name = EXCLUDED.name""",
                   (id, crop_id, name))
        audit.record(staff["uid"], "reference.variety_upsert", "variety", id)


def upsert_grade(staff, *, id, code, description="", crop_id=None):
    _require(staff)
    if not ID_RE.match(id or "") or not code or (crop_id and not crop(crop_id)):
        raise ValidationFailed(_("Grade id and code are required."))
    with db.transaction():
        db.execute("""INSERT INTO app.quality_grades (id, crop_id, code, description) VALUES (%s, %s, %s, %s)
                      ON CONFLICT (id) DO UPDATE SET crop_id = EXCLUDED.crop_id, code = EXCLUDED.code,
                        description = EXCLUDED.description""", (id, crop_id or None, code, description))
        audit.record(staff["uid"], "reference.grade_upsert", "grade", id)
