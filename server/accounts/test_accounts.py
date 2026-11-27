from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from release.models import ReleaseEvidence, ReleasePlan, ReleaseRequest
from vault.models import DesignatedPerson, VaultEntry

from .models import User


class MultiAccountCommandTests(TestCase):
    def run_command(self, **options):
        out = StringIO()
        call_command("create_test_accounts", stdout=out, **options)
        return out.getvalue()

    def test_creates_owner_reviewer_and_release_flow(self):
        output = self.run_command()

        owner = User.objects.get(email="test@yourpersonalinformation.test")
        other = User.objects.get(email="other@yourpersonalinformation.test")
        reviewer = User.objects.get(email="reviewer@yourpersonalinformation.test")

        self.assertFalse(owner.is_staff)
        self.assertFalse(other.is_staff)
        self.assertTrue(reviewer.is_staff)
        self.assertTrue(reviewer.is_superuser)
        self.assertTrue(reviewer.check_password("PreviewOnly-2026!"))

        self.assertEqual(VaultEntry.objects.filter(user=owner).count(), 8)
        self.assertEqual(VaultEntry.objects.filter(user=other).count(), 3)
        self.assertEqual(DesignatedPerson.objects.filter(user=owner).count(), 2)
        self.assertEqual(DesignatedPerson.objects.filter(user=other).count(), 2)

        plan = ReleasePlan.objects.get(user=owner)
        self.assertTrue(plan.armed)
        statuses = set(
            ReleaseRequest.objects.filter(plan=plan).values_list("status", flat=True)
        )
        self.assertIn(ReleaseRequest.Status.PENDING, statuses)
        self.assertIn(ReleaseRequest.Status.APPROVED, statuses)
        self.assertTrue(
            ReleaseEvidence.objects.filter(
                release_request__status=ReleaseRequest.Status.PENDING,
            ).exists()
        )
        self.assertIn("Released sample link", output)

    def test_command_is_idempotent(self):
        self.run_command()
        self.run_command()

        owner = User.objects.get(email="test@yourpersonalinformation.test")
        self.assertEqual(VaultEntry.objects.filter(user=owner).count(), 8)
        self.assertEqual(DesignatedPerson.objects.filter(user=owner).count(), 2)
        self.assertEqual(
            ReleaseRequest.objects.filter(
                plan__user=owner,
                status=ReleaseRequest.Status.PENDING,
            ).count(),
            1,
        )
        self.assertEqual(
            ReleaseRequest.objects.filter(
                plan__user=owner,
                status=ReleaseRequest.Status.APPROVED,
            ).count(),
            1,
        )
        self.assertEqual(
            ReleaseEvidence.objects.filter(
                release_request__status=ReleaseRequest.Status.PENDING,
            ).count(),
            1,
        )

    def test_no_release_option_skips_requests(self):
        self.run_command(no_release=True)

        owner = User.objects.get(email="test@yourpersonalinformation.test")
        self.assertEqual(ReleaseRequest.objects.filter(plan__user=owner).count(), 0)

    @override_settings(ALLOW_TEST_ACCOUNT=False)
    def test_command_is_disabled_outside_development(self):
        with self.assertRaises(CommandError):
            self.run_command()
