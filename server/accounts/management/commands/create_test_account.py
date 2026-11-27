from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django_otp.plugins.otp_static.models import StaticDevice
from django_otp.plugins.otp_totp.models import TOTPDevice

from accounts.models import User
from vault.demo import SAMPLE_ENTRIES, SAMPLE_PEOPLE
from vault.models import DesignatedPerson, VaultEntry

DEFAULT_EMAIL = "test@yourpersonalinformation.test"
DEFAULT_PASSWORD = "PreviewOnly-2026!"


class Command(BaseCommand):
    help = "Create or reset the local development test account. Disabled outside development."

    def add_arguments(self, parser):
        parser.add_argument("--email", default=DEFAULT_EMAIL)
        parser.add_argument("--password", default=DEFAULT_PASSWORD)
        parser.add_argument(
            "--no-data",
            action="store_true",
            help="Create only the account, without sample records or designated people.",
        )

    def handle(self, *args, **options):
        if not getattr(settings, "ALLOW_TEST_ACCOUNT", False):
            raise CommandError(
                "The test account command is disabled. It only runs in local development."
            )

        email = options["email"].strip().lower()
        password = options["password"]

        user, created = User.objects.get_or_create(
            email=email,
            defaults={"full_name": "Test Account"},
        )
        user.full_name = user.full_name or "Test Account"
        user.set_password(password)
        user.is_active = True
        user.email_verified = True
        user.save()
        TOTPDevice.objects.filter(user=user).delete()
        StaticDevice.objects.filter(user=user).delete()

        if not options["no_data"]:
            if not user.vault_entries.exists():
                for category, name, detail in SAMPLE_ENTRIES:
                    VaultEntry.objects.create(
                        user=user,
                        category=category,
                        name=name,
                        detail=detail,
                    )

            if not user.designated_people.exists():
                for person in SAMPLE_PEOPLE:
                    DesignatedPerson.objects.create(user=user, **person)

        state = "created" if created else "reset"
        self.stdout.write(self.style.SUCCESS(f"Test account {state}: {email} / {password}"))
        self.stdout.write("Open http://127.0.0.1:8000/login/ to sign in.")
