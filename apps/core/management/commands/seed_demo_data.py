"""Seed clearly labelled DEMO data for development and evaluation (never real live prices)."""
from datetime import date, timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.accounts import roles
from apps.accounts import services as accounts
from apps.listings import services as listings
from apps.market_prices import services as prices
from apps.offers import services as offers
from apps.profiles import services as profiles
from services import db


class Command(BaseCommand):
    help = "Seed clearly labelled DEMO accounts, prices, listings, and offers (local dev only)."

    def handle(self, *args, **options):
        if settings.AUTH_PROVIDER != "local":
            raise CommandError("seed_demo_data is only intended for AUTH_PROVIDER=local.")

        def ensure_user(email, username, password, name, role, lang="en", verify=True):
            existing = db.fetch_one("SELECT * FROM app.users WHERE username = %s", (username,))
            if existing:
                return existing
            u = accounts.register(
                email=email,
                username=username,
                password=password,
                display_name=name,
                role=role,
                language=lang,
                consent_terms=True,
                consent_privacy=True,
                allow_staff=True,
            )
            if verify and u["verification_status"] != "approved":
                db.execute("UPDATE app.users SET verification_status = 'approved' WHERE uid = %s", (u["uid"],))
                u = accounts.get_user(u["uid"])
            return u

        admin = ensure_user("demo.admin@example.invalid", "demo_admin", "DemoAdminPass123", "Demo Admin", roles.ADMIN)
        farmer = ensure_user("demo.farmer@example.invalid", "demo_farmer", "DemoFarmerPass123", "Gurpreet Singh (Demo)", roles.FARMER, "pa")
        buyer = ensure_user("demo.buyer@example.invalid", "demo_buyer", "DemoBuyerPass123", "Asha Traders (Demo)", roles.BUYER, "en")
        ensure_user("demo.transporter@example.invalid", "demo_driver", "DemoDriverPass123", "Harjit Transport (Demo)", roles.TRANSPORTER, "pa")

        if not profiles.farmer_profile(farmer["uid"]):
            profiles.save_farmer_profile(
                farmer,
                {
                    "full_name": "Gurpreet Singh (Demo)",
                    "village": "Raikot",
                    "block": "Raikot",
                    "district": "Ludhiana",
                    "state": "Punjab",
                    "contact_phone": "+919800000001",
                    "market_radius_km": 40,
                    "crops_grown": "Wheat, Paddy",
                },
            )
        if not profiles.buyer_profile(buyer["uid"]):
            profiles.save_buyer_profile(
                buyer,
                {
                    "buyer_type": "wholesaler",
                    "organisation_name": "Asha Agro Traders (Demo)",
                    "business_address": "Shop 14, Grain Market, Ludhiana",
                    "district": "Ludhiana",
                    "state": "Punjab",
                    "operating_markets": "Ludhiana, Patiala",
                    "produce_categories": "Wheat, Paddy, Maize",
                    "contact_person": "Rohan Sharma",
                    "contact_phone": "+919800000002",
                },
            )
            db.execute("UPDATE app.users SET verification_status = 'approved' WHERE uid = %s", (buyer["uid"],))
            buyer = accounts.get_user(buyer["uid"])

        # Clearly labelled DEMO price source
        src = db.fetch_one("SELECT * FROM app.price_sources WHERE is_demo = true LIMIT 1")
        if not src:
            src = prices.create_source(
                admin,
                name="[DEMO] Sample Reference Prices (Not Live Mandi Feed)",
                licence_notes="Illustrative academic demonstration figures only.",
                retrieval_method="Manual demo seed",
                reference="DEMO-SEED",
                is_demo=True,
            )

        if not db.fetch_one("SELECT 1 FROM app.market_prices LIMIT 1"):
            today = date.today()
            sample_prices = [
                ("wheat", "ludhiana_mandi", today - timedelta(days=1), "quintal", "2250", "2380", "2450", "hd_2967", "faq"),
                ("paddy_rice", "amritsar_mandi", today - timedelta(days=2), "quintal", "3400", "3650", "3850", "basmati_1121", "grade_a"),
                ("maize", "patiala_mandi", today - timedelta(days=6), "quintal", "1950", "2100", "2220", None, "faq"),
                ("potato", "ludhiana_mandi", today - timedelta(days=18), "quintal", "950", "1100", "1250", "kufri_jyoti", "grade_b"),
            ]
            for crop_id, market_id, obs, unit_id, mn, md, mx, var, grd in sample_prices:
                prices.add_price(
                    admin,
                    {
                        "crop_id": crop_id,
                        "market_id": market_id,
                        "observed_on": obs,
                        "unit_id": unit_id,
                        "min_price": mn,
                        "modal_price": md,
                        "max_price": mx,
                        "variety_id": var,
                        "grade_id": grd,
                        "source_id": src["id"],
                        "note": "DEMO sample figure — not a live mandi quote.",
                    },
                )

        if not db.fetch_one("SELECT 1 FROM app.listings LIMIT 1"):
            lst = listings.create(
                farmer,
                {
                    "crop_id": "wheat",
                    "variety_id": "hd_2967",
                    "grade_id": "faq",
                    "quantity": "50",
                    "unit_id": "quintal",
                    "village": "Raikot",
                    "district": "Ludhiana",
                    "state": "Punjab",
                    "available_from": date.today() + timedelta(days=2),
                    "pickup_terms": "buyer_picks_up",
                    "notes": "Demo lot: clean harvested wheat stored in dry bags.",
                },
                publish=True,
            )
            offers.create_offer(
                buyer,
                lst["id"],
                {
                    "quantity": "25",
                    "rate_rupees": "2400",
                    "rate_unit_id": "quintal",
                    "delivery_responsibility": "buyer_picks_up",
                    "destination": "Ludhiana Grain Market",
                    "transport_payer": "buyer",
                    "transport_cost_rupees": "1500",
                    "commission_rupees": "0",
                    "other_deductions_rupees": "250",
                    "deduction_notes": "Weighbridge fee",
                    "payment_method": "bank_transfer",
                    "payment_due_days": 2,
                    "expires_in_hours": 72,
                    "notes": "Demo offer for comparison preview.",
                },
            )
        self.stdout.write(self.style.SUCCESS("Seeded DEMO data (labelled clearly as demo)."))
