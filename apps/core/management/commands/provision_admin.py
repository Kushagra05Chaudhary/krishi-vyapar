"""Provision an administrator or specialist staff account securely via CLI (never public self-registration)."""
from django.core.management.base import BaseCommand, CommandError

from apps.accounts import roles
from apps.accounts import services as accounts
from services.errors import DomainError


class Command(BaseCommand):
    help = "Create a staff/admin user via the configured auth provider."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)
        parser.add_argument("--username", required=True)
        parser.add_argument("--password", required=True)
        parser.add_argument("--name", required=True)
        parser.add_argument("--role", default=roles.ADMIN, choices=roles.STAFF_ROLES)

    def handle(self, *args, **options):
        try:
            user = accounts.register(
                email=options["email"],
                username=options["username"],
                password=options["password"],
                display_name=options["name"],
                role=options["role"],
                language="en",
                consent_terms=True,
                consent_privacy=True,
                allow_staff=True,
            )
        except DomainError as exc:
            raise CommandError(f"{exc.message} {exc.errors}") from exc
        self.stdout.write(self.style.SUCCESS(f"Provisioned {user['role']} '{user['username']}' ({user['uid']})."))
