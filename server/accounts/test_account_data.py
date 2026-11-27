import json
import tempfile
import zipfile
from io import BytesIO
from pathlib import Path

from django.core.files.base import ContentFile
from django.test import TestCase, override_settings
from django.urls import reverse

from auditlog.models import AuditEvent
from release.models import ReleaseEvidence, ReleasePlan, ReleaseRequest
from vault.crypto import encrypt_bytes
from vault.models import DesignatedPerson, VaultAttachment, VaultEntry

from .models import User


class AccountDataTests(TestCase):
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
        self.user = User.objects.create_user(
            email="export@example.com",
            password=self.password,
            full_name="Export Owner",
        )
        self.client.force_login(self.user)

        self.entry = VaultEntry.objects.create(
            user=self.user,
            category="banks",
            name="Joint checking",
            detail="Private bank detail",
        )
        self.attachment = VaultAttachment(
            user=self.user,
            entry=self.entry,
            original_name="statement.txt",
            content_type="text/plain",
            size=len(b"Private statement"),
        )
        self.attachment.file.save(
            "statement.txt",
            ContentFile(encrypt_bytes(b"Private statement")),
            save=False,
        )
        self.attachment.save()

        self.person = DesignatedPerson.objects.create(
            user=self.user,
            full_name="Jamie Reed",
            email="jamie@example.com",
            categories=["banks"],
            note="Private note",
        )
        self.plan = ReleasePlan.objects.create(
            user=self.user,
            armed=True,
            instructions="Private instructions",
        )
        self.release_request = ReleaseRequest.objects.create(
            plan=self.plan,
            designated_person=self.person,
            requester_email="jamie@example.com",
            message="Private request",
        )
        self.evidence = ReleaseEvidence(
            release_request=self.release_request,
            original_name="certificate.pdf",
            content_type="application/pdf",
            size=len(b"%PDF-1.4 evidence"),
        )
        self.evidence.file.save(
            "evidence",
            ContentFile(encrypt_bytes(b"%PDF-1.4 evidence")),
            save=False,
        )
        self.evidence.save()

    def export(self, password=None):
        return self.client.post(
            reverse("accounts:export_data"),
            {"export-password": password or self.password},
        )

    def delete(self, password=None, confirmation="DELETE"):
        return self.client.post(
            reverse("accounts:delete_account"),
            {
                "delete-password": password or self.password,
                "delete-confirmation": confirmation,
            },
        )

    def test_account_page_renders(self):
        response = self.client.get(reverse("accounts:account"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Download your data")
        self.assertContains(response, "Delete account")

    def test_export_contains_only_the_signed_in_users_data(self):
        other = User.objects.create_user(email="other@example.com", password=self.password)
        VaultEntry.objects.create(
            user=other,
            category="banks",
            name="Other owner's record",
            detail="Not yours",
        )

        response = self.export()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/zip")

        with zipfile.ZipFile(BytesIO(response.content)) as archive:
            payload = json.loads(archive.read("account.json"))
            attachment_path = payload["vault_entries"][0]["attachments"][0]["archive_path"]
            self.assertEqual(archive.read(attachment_path), b"Private statement")

        self.assertEqual(payload["account"]["email"], "export@example.com")
        self.assertEqual(payload["vault_entries"][0]["detail"], "Private bank detail")
        self.assertEqual(payload["designated_people"][0]["note"], "Private note")
        self.assertEqual(payload["release_plan"]["instructions"], "Private instructions")
        self.assertEqual(payload["release_requests"][0]["message"], "Private request")
        self.assertNotIn("Other owner's record", json.dumps(payload))
        self.assertTrue(
            AuditEvent.objects.filter(
                user=self.user,
                action=AuditEvent.Action.ACCOUNT_EXPORTED,
            ).exists()
        )

    def test_export_requires_the_password(self):
        response = self.export(password="wrong")

        self.assertRedirects(response, reverse("accounts:account"))
        self.assertFalse(
            AuditEvent.objects.filter(
                user=self.user,
                action=AuditEvent.Action.ACCOUNT_EXPORTED,
            ).exists()
        )

    def test_delete_requires_password_and_confirmation(self):
        response = self.delete(password="wrong")

        self.assertRedirects(response, reverse("accounts:account"))
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())

        response = self.delete(confirmation="NO")
        self.assertRedirects(response, reverse("accounts:account"))
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())

    def test_delete_removes_account_data_and_files(self):
        attachment_path = Path(self.attachment.file.path)
        evidence_path = Path(self.evidence.file.path)

        response = self.delete()
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Your account is deleted")

        self.assertFalse(User.objects.filter(email="export@example.com").exists())
        self.assertFalse(VaultEntry.objects.filter(pk=self.entry.pk).exists())
        self.assertFalse(DesignatedPerson.objects.filter(pk=self.person.pk).exists())
        self.assertFalse(ReleasePlan.objects.filter(pk=self.plan.pk).exists())
        self.assertFalse(ReleaseRequest.objects.filter(pk=self.release_request.pk).exists())
        self.assertFalse(ReleaseEvidence.objects.filter(pk=self.evidence.pk).exists())
        self.assertFalse(attachment_path.exists())
        self.assertFalse(evidence_path.exists())
        self.assertTrue(
            AuditEvent.objects.filter(
                user=None,
                action=AuditEvent.Action.ACCOUNT_DELETED,
            ).exists()
        )

    def test_last_superuser_cannot_delete_themselves(self):
        superuser = User.objects.create_superuser(
            email="admin@example.com",
            password=self.password,
        )
        self.client.force_login(superuser)

        response = self.delete()

        self.assertRedirects(response, reverse("accounts:account"))
        self.assertTrue(User.objects.filter(pk=superuser.pk).exists())
