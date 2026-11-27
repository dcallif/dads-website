from datetime import timedelta

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.urls import reverse
from django.utils import timezone
from django_otp.plugins.otp_static.models import StaticDevice
from django_otp.plugins.otp_totp.models import TOTPDevice

from accounts.models import User
from release.models import ReleaseEvidence, ReleasePlan, ReleaseRequest
from release.tokens import make_access_token
from vault.crypto import encrypt_bytes
from vault.demo import SAMPLE_ENTRIES, SAMPLE_PEOPLE
from vault.models import DesignatedPerson, VaultEntry

DEFAULT_PASSWORD = "PreviewOnly-2026!"

OWNERS = [
    ("test@yourpersonalinformation.test", "Test Owner"),
    ("other@yourpersonalinformation.test", "Second Owner"),
]
REVIEWER = ("reviewer@yourpersonalinformation.test", "Test Reviewer")

OTHER_ENTRIES = [
    ("banks", "Credit union", "Mountain Credit Union · acct •••• 1180"),
    ("contacts", "Alex Morgan", "Niece · (555) 014-9900"),
    ("stories", "The cabin", "Story · 4 min read"),
]

OTHER_PEOPLE = [
    {
        "full_name": "Alex Morgan",
        "email": "alex.morgan@example.com",
        "relationship": "Niece",
        "categories": ["contacts", "stories"],
        "note": "Knows where the cabin keys are kept.",
    },
    {
        "full_name": "Casey Morgan",
        "email": "casey.morgan@example.com",
        "relationship": "Nephew",
        "categories": ["banks"],
        "note": "Secondary contact.",
    },
]


class Command(BaseCommand):
    help = "Create multiple local development accounts and a sample release flow."

    def add_arguments(self, parser):
        parser.add_argument("--password", default=DEFAULT_PASSWORD)
        parser.add_argument(
            "--no-release",
            action="store_true",
            help="Create accounts and vault data without arming the release plan or seeding requests.",
        )

    def handle(self, *args, **options):
        if not getattr(settings, "ALLOW_TEST_ACCOUNT", False):
            raise CommandError(
                "The test account command is disabled. It only runs in local development."
            )

        password = options["password"]
        reviewer = self._ensure_user(REVIEWER[0], REVIEWER[1], password, reviewer=True)

        owners = {}
        for email, full_name in OWNERS:
            user = self._ensure_user(email, full_name, password)
            self._ensure_entries(user, OTHER_ENTRIES if email.startswith("other@") else SAMPLE_ENTRIES)
            people = OTHER_PEOPLE if email.startswith("other@") else SAMPLE_PEOPLE
            self._ensure_people(user, people)
            owners[email] = user

        access_url = None
        if not options["no_release"]:
            primary = owners["test@yourpersonalinformation.test"]
            plan = ReleasePlan.objects.get_or_create(user=primary)[0]
            plan.armed = True
            plan.armed_at = plan.armed_at or timezone.now()
            plan.save(update_fields=["armed", "armed_at", "updated_at"])

            jamie = primary.designated_people.get(email="jamie.reed@example.com")
            pending, _ = ReleaseRequest.objects.get_or_create(
                plan=plan,
                designated_person=jamie,
                status=ReleaseRequest.Status.PENDING,
                defaults={"requester_email": jamie.email, "message": "Local test request."},
            )
            self._ensure_evidence(pending)

            marcus = primary.designated_people.get(email="marcus.reed@example.com")
            approved, _ = ReleaseRequest.objects.get_or_create(
                plan=plan,
                designated_person=marcus,
                status=ReleaseRequest.Status.APPROVED,
                defaults={"requester_email": marcus.email},
            )
            approved.reviewed_by = reviewer
            approved.reviewed_at = timezone.now()
            approved.identity_verified = True
            approved.evidence_reviewed = True
            approved.access_expires_at = timezone.now() + timedelta(
                days=settings.RELEASE_ACCESS_DAYS
            )
            approved.save(
                update_fields=[
                    "reviewed_by",
                    "reviewed_at",
                    "identity_verified",
                    "evidence_reviewed",
                    "access_expires_at",
                ]
            )

            token = make_access_token(approved)
            access_url = f"http://127.0.0.1:8000{reverse('release:access', args=[token])}"

        self.stdout.write(self.style.SUCCESS("Test accounts ready:"))
        for email, _ in OWNERS:
            self.stdout.write(f"  Owner:    {email} / {password}")
        self.stdout.write(f"  Reviewer: {REVIEWER[0]} / {password}  (admin)")
        self.stdout.write("  Open http://127.0.0.1:8000/login/ to sign in.")
        if access_url:
            self.stdout.write(f"  Released sample link (Marcus): {access_url}")

    def _ensure_user(self, email, full_name, password, reviewer=False):
        user, _ = User.objects.update_or_create(
            email=email,
            defaults={
                "full_name": full_name,
                "email_verified": True,
                "is_active": True,
                "is_staff": reviewer,
                "is_superuser": reviewer,
            },
        )
        user.set_password(password)
        user.save()
        TOTPDevice.objects.filter(user=user).delete()
        StaticDevice.objects.filter(user=user).delete()
        return user

    def _ensure_entries(self, user, entries):
        if user.vault_entries.exists():
            return
        for category, name, detail in entries:
            VaultEntry.objects.create(
                user=user,
                category=category,
                name=name,
                detail=detail,
            )

    def _ensure_people(self, user, people):
        for person in people:
            DesignatedPerson.objects.update_or_create(
                user=user,
                email=person["email"],
                defaults=person,
            )

    def _ensure_evidence(self, release_request):
        if release_request.evidence.exists():
            return
        evidence = ReleaseEvidence(
            release_request=release_request,
            original_name="sample-death-certificate.pdf",
            content_type="application/pdf",
            size=len(b"%PDF-1.4 sample evidence"),
        )
        evidence.file.save(
            "evidence",
            ContentFile(encrypt_bytes(b"%PDF-1.4 sample evidence")),
            save=False,
        )
        evidence.save()
