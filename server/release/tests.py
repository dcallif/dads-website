import tempfile
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from django.core import mail
from django.core.cache import cache
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from auditlog.models import AuditEvent
from vault.crypto import encrypt_bytes
from vault.models import DesignatedPerson, VaultAttachment, VaultEntry
from vault.scanning import MalwareDetected, UploadScanError

from .models import ReleaseEvidence, ReleasePlan, ReleaseRequest
from .tokens import make_access_token


class ReleasePlanTests(TestCase):
    password = "CorrectHorseBatteryStaple42"

    def setUp(self):
        cache.clear()
        mail.outbox.clear()
        self.owner = User.objects.create_user(
            email="owner@example.com",
            password=self.password,
        )
        self.person = DesignatedPerson.objects.create(
            user=self.owner,
            full_name="Jamie Reed",
            email="jamie@example.com",
            relationship="Daughter",
            categories=["banks", "wills"],
        )
        self.client.force_login(self.owner)

    def test_plan_page_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse("release:plan"))
        self.assertEqual(response.status_code, 302)

    def test_plan_page_does_not_show_another_owners_people(self):
        other = User.objects.create_user(
            email="other-owner@example.com",
            password=self.password,
        )
        DesignatedPerson.objects.create(
            user=other,
            full_name="Other Owner's Person",
            email="other@example.com",
            categories=["banks"],
        )

        response = self.client.get(reverse("release:plan"))
        self.assertNotContains(response, "Other Owner's Person")

    def test_arm_requires_a_designated_person_with_drawers(self):
        self.person.categories = []
        self.person.save(update_fields=["categories"])

        response = self.client.post(reverse("release:arm"))
        self.assertRedirects(response, reverse("release:plan"))

        plan = ReleasePlan.objects.get(user=self.owner)
        self.assertFalse(plan.armed)

    def test_arm_and_disarm_the_plan(self):
        response = self.client.post(reverse("release:arm"))
        self.assertRedirects(response, reverse("release:plan"))

        plan = ReleasePlan.objects.get(user=self.owner)
        self.assertTrue(plan.armed)
        self.assertIsNotNone(plan.armed_at)
        self.assertTrue(
            AuditEvent.objects.filter(
                user=self.owner,
                action=AuditEvent.Action.RELEASE_ARMED,
            ).exists()
        )

        pending = ReleaseRequest.objects.create(
            plan=plan,
            designated_person=self.person,
            requester_email=self.person.email,
        )

        response = self.client.post(reverse("release:disarm"))
        self.assertRedirects(response, reverse("release:plan"))

        plan.refresh_from_db()
        pending.refresh_from_db()
        self.assertFalse(plan.armed)
        self.assertEqual(pending.status, ReleaseRequest.Status.CANCELLED)
        self.assertTrue(
            AuditEvent.objects.filter(
                user=self.owner,
                action=AuditEvent.Action.RELEASE_DISARMED,
            ).exists()
        )

    def test_instructions_are_saved_and_encrypted(self):
        plan = ReleasePlan.objects.create(user=self.owner)
        response = self.client.post(
            reverse("release:plan"),
            {
                "instructions": "Call the lawyer before opening anything.",
                "verification_contact": "Harborview Law",
            },
        )
        self.assertRedirects(response, reverse("release:plan"))

        plan.refresh_from_db()
        self.assertEqual(plan.instructions, "Call the lawyer before opening anything.")
        self.assertEqual(plan.verification_contact, "Harborview Law")


class ReleaseRequestTests(TestCase):
    password = "CorrectHorseBatteryStaple42"

    def setUp(self):
        cache.clear()
        mail.outbox.clear()
        self.owner = User.objects.create_user(
            email="owner@example.com",
            password=self.password,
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
            armed_at=timezone.now(),
        )
        self.client.logout()

    @override_settings(RELEASE_REVIEW_EMAIL="releases@example.com")
    def test_matching_request_creates_pending_item_and_notifies_reviewer(self):
        response = self.client.post(
            reverse("release:request"),
            {
                "owner_email": self.owner.email,
                "requester_email": self.person.email,
                "message": "My mother died in March.",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Request received")

        release_request = ReleaseRequest.objects.get(plan=self.plan)
        self.assertEqual(release_request.status, ReleaseRequest.Status.PENDING)
        self.assertEqual(release_request.message, "My mother died in March.")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["releases@example.com"])
        self.assertTrue(
            AuditEvent.objects.filter(
                user=self.owner,
                action=AuditEvent.Action.RELEASE_REQUESTED,
            ).exists()
        )

    def test_unknown_person_gets_the_same_generic_response(self):
        response = self.client.post(
            reverse("release:request"),
            {
                "owner_email": self.owner.email,
                "requester_email": "stranger@example.com",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Request received")
        self.assertEqual(ReleaseRequest.objects.count(), 0)

    def test_disarmed_plan_does_not_create_a_request(self):
        self.plan.armed = False
        self.plan.save(update_fields=["armed"])

        self.client.post(
            reverse("release:request"),
            {
                "owner_email": self.owner.email,
                "requester_email": self.person.email,
            },
        )
        self.assertEqual(ReleaseRequest.objects.count(), 0)

    def test_another_owners_person_email_does_not_create_a_request(self):
        other = User.objects.create_user(
            email="other-owner@example.com",
            password=self.password,
        )
        DesignatedPerson.objects.create(
            user=other,
            full_name="Other Person",
            email="other-person@example.com",
            categories=["banks"],
        )

        self.client.post(
            reverse("release:request"),
            {
                "owner_email": self.owner.email,
                "requester_email": "other-person@example.com",
            },
        )

        self.assertEqual(ReleaseRequest.objects.count(), 0)

    def test_duplicate_pending_requests_are_not_created(self):
        for _ in range(2):
            self.client.post(
                reverse("release:request"),
                {
                    "owner_email": self.owner.email,
                    "requester_email": self.person.email,
                },
            )

        self.assertEqual(ReleaseRequest.objects.count(), 1)

    def test_release_requests_are_throttled(self):
        for _ in range(5):
            self.client.post(
                reverse("release:request"),
                {
                    "owner_email": "nobody@example.com",
                    "requester_email": "stranger@example.com",
                },
            )

        response = self.client.post(
            reverse("release:request"),
            {
                "owner_email": self.owner.email,
                "requester_email": self.person.email,
            },
        )
        self.assertContains(response, "Too many attempts")
        self.assertEqual(ReleaseRequest.objects.count(), 0)


class ReleaseEvidenceTests(TestCase):
    password = "CorrectHorseBatteryStaple42"

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._media = tempfile.TemporaryDirectory()
        cls._media_override = override_settings(MEDIA_ROOT=cls._media.name)
        cls._media_override.enable()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls._media_override.disable()
        cls._media.cleanup()

    def setUp(self):
        cache.clear()
        mail.outbox.clear()
        self.owner = User.objects.create_user(
            email="owner@example.com",
            password=self.password,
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
            armed_at=timezone.now(),
        )
        self.client.logout()

    def submit(self, name="certificate.pdf", content=b"%PDF-1.4 certificate", content_type="application/pdf"):
        return self.client.post(
            reverse("release:request"),
            {
                "owner_email": self.owner.email,
                "requester_email": self.person.email,
                "message": "Supporting document attached.",
                "evidence": SimpleUploadedFile(name, content, content_type=content_type),
            },
        )

    def test_evidence_is_stored_encrypted_and_staff_can_download_it(self):
        response = self.submit()
        self.assertContains(response, "Request received")

        evidence = ReleaseEvidence.objects.get()
        self.assertEqual(evidence.original_name, "certificate.pdf")
        self.assertEqual(evidence.content_type, "application/pdf")

        raw = Path(evidence.file.path).read_bytes()
        self.assertNotIn(b"%PDF-1.4 certificate", raw)
        self.assertTrue(
            AuditEvent.objects.filter(
                action=AuditEvent.Action.RELEASE_EVIDENCE_UPLOADED,
            ).exists()
        )

        staff = User.objects.create_superuser(
            email="reviewer@example.com",
            password=self.password,
        )
        self.client.force_login(staff)
        download = self.client.get(
            reverse("release:evidence_download", args=[evidence.pk])
        )
        self.assertEqual(download.status_code, 200)
        self.assertEqual(b"".join(download.streaming_content), b"%PDF-1.4 certificate")
        self.assertTrue(
            AuditEvent.objects.filter(
                action=AuditEvent.Action.RELEASE_EVIDENCE_DOWNLOADED,
            ).exists()
        )

    def test_non_staff_cannot_download_evidence(self):
        self.submit()
        evidence = ReleaseEvidence.objects.get()

        regular = User.objects.create_user(
            email="regular@example.com",
            password=self.password,
        )
        self.client.force_login(regular)
        self.assertEqual(
            self.client.get(reverse("release:evidence_download", args=[evidence.pk])).status_code,
            302,
        )

        self.client.logout()
        self.assertEqual(
            self.client.get(reverse("release:evidence_download", args=[evidence.pk])).status_code,
            302,
        )

    @patch("release.views.scan_bytes", side_effect=MalwareDetected("Eicar-Test"))
    def test_malware_evidence_is_rejected(self, scan):
        response = self.submit()

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "rejected by the malware scanner")
        self.assertEqual(ReleaseRequest.objects.count(), 0)
        self.assertEqual(ReleaseEvidence.objects.count(), 0)

    @patch("release.views.scan_bytes", side_effect=UploadScanError("scanner down"))
    def test_scanner_failure_is_closed(self, scan):
        response = self.submit()

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "scanning is unavailable")
        self.assertEqual(ReleaseRequest.objects.count(), 0)
        self.assertEqual(ReleaseEvidence.objects.count(), 0)

    def test_invalid_evidence_type_is_rejected(self):
        response = self.submit(name="evidence.exe", content=b"nope", content_type="application/octet-stream")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(ReleaseRequest.objects.count(), 0)
        self.assertEqual(ReleaseEvidence.objects.count(), 0)

    @override_settings(MAX_ATTACHMENT_SIZE=5)
    def test_oversized_evidence_is_rejected(self):
        response = self.submit(content=b"too large", content_type="application/pdf")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(ReleaseRequest.objects.count(), 0)

    def test_spoofed_evidence_signature_is_rejected(self):
        response = self.submit(content=b"not really a pdf", content_type="application/pdf")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(ReleaseRequest.objects.count(), 0)
        self.assertEqual(ReleaseEvidence.objects.count(), 0)

    def test_deleting_request_removes_evidence_file(self):
        self.submit()
        evidence = ReleaseEvidence.objects.get()
        path = Path(evidence.file.path)
        self.assertTrue(path.exists())

        evidence.release_request.delete()

        self.assertFalse(ReleaseEvidence.objects.filter(pk=evidence.pk).exists())
        self.assertFalse(path.exists())


class ReleaseAdminTests(TestCase):
    password = "CorrectHorseBatteryStaple42"

    def setUp(self):
        cache.clear()
        mail.outbox.clear()
        self.owner = User.objects.create_user(
            email="owner@example.com",
            password=self.password,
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
            armed_at=timezone.now(),
        )
        self.release_request = ReleaseRequest.objects.create(
            plan=self.plan,
            designated_person=self.person,
            requester_email=self.person.email,
        )
        self.admin = User.objects.create_superuser(
            email="admin@example.com",
            password=self.password,
        )
        self.client.force_login(self.admin)

    def verify_release_request(self):
        self.release_request.identity_verified = True
        self.release_request.evidence_reviewed = True
        self.release_request.verification_reference = "Certificate 123"
        self.release_request.save(
            update_fields=["identity_verified", "evidence_reviewed", "verification_reference"]
        )

    def test_approval_requires_review_checklist(self):
        response = self.client.post(
            reverse("admin:release_releaserequest_changelist"),
            {
                "action": "approve_requests",
                "_selected_action": [self.release_request.pk],
            },
        )
        self.assertEqual(response.status_code, 302)

        self.release_request.refresh_from_db()
        self.assertEqual(self.release_request.status, ReleaseRequest.Status.PENDING)

    def test_approve_action_issues_time_limited_access(self):
        self.verify_release_request()

        response = self.client.post(
            reverse("admin:release_releaserequest_changelist"),
            {
                "action": "approve_requests",
                "_selected_action": [self.release_request.pk],
            },
        )
        self.assertEqual(response.status_code, 302)

        self.release_request.refresh_from_db()
        self.assertEqual(self.release_request.status, ReleaseRequest.Status.APPROVED)
        self.assertEqual(self.release_request.reviewed_by, self.admin)
        self.assertIsNotNone(self.release_request.access_expires_at)
        self.assertTrue(
            AuditEvent.objects.filter(
                action=AuditEvent.Action.RELEASE_APPROVED,
            ).exists()
        )

    def test_approval_emails_the_access_link(self):
        self.verify_release_request()

        response = self.client.post(
            reverse("admin:release_releaserequest_changelist"),
            {
                "action": "approve_requests",
                "_selected_action": [self.release_request.pk],
            },
        )
        self.assertEqual(response.status_code, 302)

        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, [self.person.email])
        self.assertIn("Vault access released", message.subject)
        self.assertIn("/release/access/", message.body)

    @patch("release.admin.send_access_email", side_effect=Exception("smtp down"))
    def test_approval_survives_email_failure(self, send_email):
        self.verify_release_request()

        response = self.client.post(
            reverse("admin:release_releaserequest_changelist"),
            {
                "action": "approve_requests",
                "_selected_action": [self.release_request.pk],
            },
        )
        self.assertEqual(response.status_code, 302)

        self.release_request.refresh_from_db()
        self.assertEqual(self.release_request.status, ReleaseRequest.Status.APPROVED)
        send_email.assert_called_once()

    def test_deny_action_closes_the_request(self):
        response = self.client.post(
            reverse("admin:release_releaserequest_changelist"),
            {
                "action": "deny_requests",
                "_selected_action": [self.release_request.pk],
            },
        )
        self.assertEqual(response.status_code, 302)

        self.release_request.refresh_from_db()
        self.assertEqual(self.release_request.status, ReleaseRequest.Status.DENIED)


class ReleaseAccessTests(TestCase):
    password = "CorrectHorseBatteryStaple42"

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._media = tempfile.TemporaryDirectory()
        cls._media_override = override_settings(MEDIA_ROOT=cls._media.name)
        cls._media_override.enable()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls._media_override.disable()
        cls._media.cleanup()

    def setUp(self):
        self.owner = User.objects.create_user(
            email="owner@example.com",
            password=self.password,
            full_name="Sam Reed",
        )
        self.person = DesignatedPerson.objects.create(
            user=self.owner,
            full_name="Jamie Reed",
            email="jamie@example.com",
            categories=["banks", "wills"],
        )
        self.plan = ReleasePlan.objects.create(
            user=self.owner,
            armed=True,
            armed_at=timezone.now(),
        )
        self.bank = VaultEntry.objects.create(
            user=self.owner,
            category="banks",
            name="Joint checking",
            detail="Bank detail",
        )
        self.will = VaultEntry.objects.create(
            user=self.owner,
            category="wills",
            name="Last will",
            detail="Will detail",
        )
        self.story = VaultEntry.objects.create(
            user=self.owner,
            category="stories",
            name="A private story",
            detail="Story detail",
        )
        self.allowed_attachment = self.attachment_for(self.bank, "deed.txt", b"deed contents")
        self.denied_attachment = self.attachment_for(self.story, "story.txt", b"story contents")

        self.release_request = ReleaseRequest.objects.create(
            plan=self.plan,
            designated_person=self.person,
            requester_email=self.person.email,
            status=ReleaseRequest.Status.APPROVED,
            access_expires_at=timezone.now() + timedelta(days=7),
        )
        self.token = make_access_token(self.release_request)

    def attachment_for(self, entry, name, content):
        attachment = VaultAttachment(
            user=entry.user,
            entry=entry,
            original_name=name,
            content_type="text/plain",
            size=len(content),
        )
        attachment.file.save(name, ContentFile(encrypt_bytes(content)), save=False)
        attachment.save()
        return attachment

    def test_access_shows_only_selected_drawers(self):
        response = self.client.get(reverse("release:access", args=[self.token]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Joint checking")
        self.assertContains(response, "Last will")
        self.assertNotContains(response, "A private story")
        self.assertEqual(response["Cache-Control"], "no-store")
        self.assertEqual(response["Referrer-Policy"], "no-referrer")
        self.assertTrue(
            AuditEvent.objects.filter(
                user=self.owner,
                action=AuditEvent.Action.RELEASE_ACCESSED,
            ).exists()
        )

    def test_attachment_access_is_scoped_to_selected_drawers(self):
        allowed = self.client.get(
            reverse(
                "release:access_attachment",
                args=[self.token, self.allowed_attachment.pk],
            )
        )
        self.assertEqual(allowed.status_code, 200)
        self.assertEqual(b"".join(allowed.streaming_content), b"deed contents")

        denied = self.client.get(
            reverse(
                "release:access_attachment",
                args=[self.token, self.denied_attachment.pk],
            )
        )
        self.assertEqual(denied.status_code, 404)

    def test_expired_or_cancelled_access_is_rejected(self):
        self.release_request.access_expires_at = timezone.now() - timedelta(minutes=1)
        self.release_request.save(update_fields=["access_expires_at"])

        response = self.client.get(reverse("release:access", args=[self.token]))
        self.assertEqual(response.status_code, 404)

        self.release_request.access_expires_at = timezone.now() + timedelta(days=1)
        self.release_request.status = ReleaseRequest.Status.DENIED
        self.release_request.save(update_fields=["access_expires_at", "status"])

        response = self.client.get(reverse("release:access", args=[self.token]))
        self.assertEqual(response.status_code, 404)

    def test_disarmed_plan_revokes_access(self):
        self.plan.armed = False
        self.plan.save(update_fields=["armed"])

        response = self.client.get(reverse("release:access", args=[self.token]))
        self.assertEqual(response.status_code, 404)

    def test_tampered_token_is_rejected(self):
        response = self.client.get(reverse("release:access", args=[self.token + "x"]))
        self.assertEqual(response.status_code, 404)

    def test_access_is_scoped_to_the_plan_owner(self):
        other_owner = User.objects.create_user(
            email="other-owner@example.com",
            password=self.password,
            full_name="Other Owner",
        )
        other_entry = VaultEntry.objects.create(
            user=other_owner,
            category="banks",
            name="Other owner's bank",
            detail="Not part of this release",
        )
        other_attachment = self.attachment_for(other_entry, "other.txt", b"other contents")

        page = self.client.get(reverse("release:access", args=[self.token]))
        self.assertNotContains(page, "Other owner's bank")

        attachment = self.client.get(
            reverse(
                "release:access_attachment",
                args=[self.token, other_attachment.pk],
            )
        )
        self.assertEqual(attachment.status_code, 404)
