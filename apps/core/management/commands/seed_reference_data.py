"""Seed controlled crop, variety, unit, grade, and market reference data (FR-027, FR-077)."""
from django.core.management.base import BaseCommand

from services import db

CROPS = [
    ("wheat", "Wheat", "गेहूं", "ਕਣਕ", "gehu,gehun,kanak,gandum"),
    ("paddy_rice", "Paddy / Rice", "धान / चावल", "ਝੋਨਾ / ਚਾਵਲ", "dhan,chawal,jhona,basmati,paddy"),
    ("maize", "Maize / Corn", "मक्का", "ਮੱਕੀ", "makka,makki,corn"),
    ("cotton", "Cotton", "कपास / नरमा", "ਕਪਾਹ / ਨਰਮਾ", "kapas,narma,kapah"),
    ("mustard", "Mustard", "सरसों", "ਸਰ੍ਹੋਂ", "sarson,sarhon,rai"),
    ("potato", "Potato", "आलू", "ਆਲੂ", "aloo,alu"),
    ("onion", "Onion", "प्याज", "ਪਿਆਜ਼", "pyaz,pyaj,kanda"),
    ("tomato", "Tomato", "टमाटर", "ਟਮਾਟਰ", "tamatar"),
    ("chickpea", "Chickpea / Chana", "चना", "ਛੋਲੇ", "chana,chhole"),
    ("moong", "Green Gram / Moong", "मूंग", "ਮੂੰਗੀ", "moong,mungi"),
]

UNITS = [
    ("kg", "Kilogram (kg)", "किलोग्राम (kg)", "ਕਿਲੋਗ੍ਰਾਮ (kg)", "1.0000"),
    ("quintal", "Quintal (100 kg)", "क्विंटल (100 kg)", "ਕੁਇੰਟਲ (100 kg)", "100.0000"),
    ("tonne", "Metric Tonne (1000 kg)", "टन (1000 kg)", "ਟਨ (1000 kg)", "1000.0000"),
    ("bag_50kg", "50 kg Bag", "50 किलो बोरी", "50 ਕਿਲੋ ਬੋਰੀ", "50.0000"),
]

VARIETIES = [
    ("pbw_343", "wheat", "PBW 343"),
    ("hd_2967", "wheat", "HD 2967"),
    ("basmati_1121", "paddy_rice", "Pusa Basmati 1121"),
    ("pr_126", "paddy_rice", "PR 126"),
    ("kufri_jyoti", "potato", "Kufri Jyoti"),
    ("nasik_red", "onion", "Nashik Red"),
]

GRADES = [
    ("faq", None, "FAQ", "Fair Average Quality"),
    ("grade_a", None, "Grade A", "Clean, uniform lot with low moisture/foreign matter"),
    ("grade_b", None, "Grade B", "Standard commercial lot"),
]

MARKETS = [
    ("ludhiana_mandi", "Ludhiana Grain Market", "Ludhiana", "Punjab"),
    ("amritsar_mandi", "Amritsar Bhagtanwala Mandi", "Amritsar", "Punjab"),
    ("patiala_mandi", "Patiala Anaj Mandi", "Patiala", "Punjab"),
    ("bathinda_mandi", "Bathinda Grain Market", "Bathinda", "Punjab"),
    ("karnal_mandi", "Karnal Anaj Mandi", "Karnal", "Haryana"),
    ("azadpur_mandi", "Azadpur Mandi", "North Delhi", "Delhi"),
]


class Command(BaseCommand):
    help = "Idempotently seed controlled crops, varieties, units, grades, and markets."

    def handle(self, *args, **options):
        with db.transaction():
            for cid, en, hi, pa, syn in CROPS:
                db.execute(
                    """INSERT INTO app.crops (id, name_en, name_hi, name_pa, synonyms, active)
                       VALUES (%s, %s, %s, %s, %s, true)
                       ON CONFLICT (id) DO UPDATE SET name_en = EXCLUDED.name_en, name_hi = EXCLUDED.name_hi,
                         name_pa = EXCLUDED.name_pa, synonyms = EXCLUDED.synonyms""",
                    (cid, en, hi, pa, syn),
                )
            for uid, en, hi, pa, factor in UNITS:
                db.execute(
                    """INSERT INTO app.units (id, name_en, name_hi, name_pa, kg_factor)
                       VALUES (%s, %s, %s, %s, %s)
                       ON CONFLICT (id) DO UPDATE SET name_en = EXCLUDED.name_en, name_hi = EXCLUDED.name_hi,
                         name_pa = EXCLUDED.name_pa, kg_factor = EXCLUDED.kg_factor""",
                    (uid, en, hi, pa, factor),
                )
            for vid, cid, name in VARIETIES:
                db.execute(
                    """INSERT INTO app.varieties (id, crop_id, name) VALUES (%s, %s, %s)
                       ON CONFLICT (id) DO UPDATE SET crop_id = EXCLUDED.crop_id, name = EXCLUDED.name""",
                    (vid, cid, name),
                )
            for gid, cid, code, desc in GRADES:
                db.execute(
                    """INSERT INTO app.quality_grades (id, crop_id, code, description) VALUES (%s, %s, %s, %s)
                       ON CONFLICT (id) DO UPDATE SET crop_id = EXCLUDED.crop_id, code = EXCLUDED.code,
                         description = EXCLUDED.description""",
                    (gid, cid, code, desc),
                )
            for mid, name, district, state in MARKETS:
                db.execute(
                    """INSERT INTO app.markets (id, name, district, state) VALUES (%s, %s, %s, %s)
                       ON CONFLICT (id) DO UPDATE SET name = EXCLUDED.name, district = EXCLUDED.district,
                         state = EXCLUDED.state""",
                    (mid, name, district, state),
                )
        self.stdout.write(self.style.SUCCESS("Seeded reference data."))
