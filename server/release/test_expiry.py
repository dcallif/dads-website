from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.core import mail
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from auditlog.models import AuditEvent
from vault.models import DesignatedPerson

from .models import ReleasePlan, ReleaseRequest


class ReleaseExpiryTests(TestCase):
    def setUp(self):
        mail.outbox.clear()
        self.owner = User.objects.create_user(
            email="owner@example.com",
            password="CorrectHorseBatteryStaple42",
        )
        self.person = DesignatedPerson.objects.create(
            user=self.owner,
            full_name="Jamie Reed",
            email="jamie@example.com",
            categories=["banks"],
        )
        self.plan = ReleasePlan.objects.create(
            user=self.owner,
            armed=True,
        )
        self.expired = ReleaseRequest.objects.create(
            plan=self.plan,
            designated_person=self.person,
            requester_email=self.person.email,
            status=ReleaseRequest.Status.APPROVED,
            access_expires_at=timezone.now() - timedelta(minutes=1),
        )
        self.active = ReleaseRequest.objects.create(
            plan=self.plan,
            designated_person=self.person,
            requester_email=self.person.email,
            status=ReleaseRequest.Status.APPROVED,
            access_expires_at=timezone.now() + timedelta(days=1),
        )

    def run_command(self, **options):
        out = StringIO()
        call_command("expire_release_requests", stdout=out, **options)
        return out.getvalue()

    def test_expiry_marks_requests_and_emails_requester(self):
        output = self.run_command()

        self.expired.refresh_from_db()
        self.active.refresh_from_db()
        self.assertEqual(self.expired.status, ReleaseRequest.Status.EXPIRED)
        self.assertEqual(self.active.status, ReleaseRequest.Status.APPROVED)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.person.email])
        self.assertIn("expired", mail.outbox[0].subject.lower())
        self.assertTrue(
            AuditEvent.objects.filter(
                user=self.owner,
                action=AuditEvent.Action.RELEASE_EXPIRED,
            ).exists()
        )
        self.assertIn("Expired 1 release request", output)

    def test_dry_run_changes_nothing(self):
        output = self.run_command(dry_run=True)

        self.expired.refresh_from_db()
        self.assertEqual(self.expired.status, ReleaseRequest.Status.APPROVED)
        self.assertEqual(len(mail.outbox), 0)
        self.assertIn("Would expire 1", output)

    def test_no_email_option_still_expires(self):
        self.run_command(no_email=True)

        self.expired.refresh_from_db()
        self.assertEqual(self.expired.status, ReleaseRequest.Status.EXPIRED)
        self.assertEqual(len(mail.outbox), 0)

    @patch("release.management.commands.expire_release_requests.send_expiry_email", side_effect=Exception("smtp down"))
    def test_email_failure_does_not_block_expiry(self, send_email):
        output = self.run_command()

        self.expired.refresh_from_db()
        self.assertEqual(self.expired.status, ReleaseRequest.Status.EXPIRED)
        send_email.assert_called_once()
        self.assertIn("failures 1", output)
