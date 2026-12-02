"""Compile locale/*.po -> *.mo using polib (no system gettext binaries required)."""
from pathlib import Path

import polib
from django.conf import settings
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Compile .po translation files in locale/ into .mo files."

    def handle(self, *args, **options):
        loc_dir = Path(settings.BASE_DIR) / "locale"
        count = 0
        for po_path in sorted(loc_dir.glob("*/LC_MESSAGES/*.po")):
            mo_path = po_path.with_suffix(".mo")
            po = polib.pofile(str(po_path))
            po.save_as_mofile(str(mo_path))
            count += 1
            self.stdout.write(f"Compiled {po_path.relative_to(settings.BASE_DIR)}")
        self.stdout.write(self.style.SUCCESS(f"Compiled {count} translation file(s)."))
