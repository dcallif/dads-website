import tempfile
from pathlib import Path
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from auditlog.models import AuditEvent
from release.models import ReleasePlan

from .models import DesignatedPerson, VaultAttachment, VaultEntry
from .scanning import MalwareDetected, UploadScanError


class VaultTests(TestCase):
    password = "CorrectHorseBatteryStaple42"

    def setUp(self):
        self.user = User.objects.create_user(email="sam@example.com", password=self.password)
        self.client.force_login(self.user)
        self.plaintext = "First Colorado Bank · acct 4821"
        self.entry = VaultEntry.objects.create(
            user=self.user,
            category="banks",
            name="Joint checking",
            detail=self.plaintext,
        )

    def test_overview_and_category_render(self):
        response = self.client.get(reverse("vault:overview"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Your vault")
        self.assertContains(response, "Set up your vault")

        response = self.client.get(reverse("vault:category", args=["banks"]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Joint checking")

    def test_setup_guide_tracks_progress(self):
        response = self.client.get(reverse("vault:overview"))
        self.assertEqual(response.context["setup_done"], 1)
        self.assertContains(response, "1 of 4 complete")

        DesignatedPerson.objects.create(
            user=self.user,
            full_name="Jamie Reed",
            email="jamie@example.com",
            categories=["banks"],
        )
        ReleasePlan.objects.create(user=self.user, armed=True)

        response = self.client.get(reverse("vault:overview"))
        self.assertEqual(response.context["setup_done"], 3)
        self.assertContains(response, "3 of 4 complete")
        self.assertNotContains(response, "Your vault is set up.")

    def test_unknown_category_is_404(self):
        response = self.client.get(reverse("vault:category", args=["not-a-drawer"]))
        self.assertEqual(response.status_code, 404)

    def test_login_required(self):
        self.client.logout()
        response = self.client.get(reverse("vault:overview"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)

    def test_detail_is_encrypted_in_the_database(self):
        with connection.cursor() as cursor:
            cursor.execute("SELECT detail FROM vault_vaultentry WHERE id = %s", [self.entry.pk])
            raw = cursor.fetchone()[0]

        self.assertNotEqual(raw, self.plaintext)
        self.assertNotIn(self.plaintext, str(raw))
        self.assertEqual(VaultEntry.objects.get(pk=self.entry.pk).detail, self.plaintext)

    def test_add_entry(self):
        response = self.client.post(
            reverse("vault:add"),
            {"category": "cards", "name": "Everyday Visa", "detail": "•••• 4412"},
        )

        self.assertRedirects(response, reverse("vault:category", args=["cards"]))
        entry = VaultEntry.objects.get(user=self.user, name="Everyday Visa")
        self.assertEqual(entry.detail, "•••• 4412")

    def test_invalid_add_reopens_dialog(self):
        response = self.client.post(
            reverse("vault:add"),
            {"category": "banks", "name": "", "detail": "Missing a name"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "data-open")
        self.assertEqual(VaultEntry.objects.filter(user=self.user).count(), 1)

    def test_edit_page_renders(self):
        response = self.client.get(reverse("vault:edit", args=[self.entry.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Edit record")
        self.assertContains(response, self.plaintext)

    def test_edit_entry(self):
        response = self.client.post(
            reverse("vault:edit", args=[self.entry.pk]),
            {"category": "banks", "name": "Joint checking", "detail": "Updated details"},
        )

        self.assertRedirects(response, reverse("vault:category", args=["banks"]))
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.detail, "Updated details")

    def test_delete_entry(self):
        response = self.client.post(reverse("vault:delete", args=[self.entry.pk]))

        self.assertRedirects(response, reverse("vault:category", args=["banks"]))
        self.assertFalse(VaultEntry.objects.filter(pk=self.entry.pk).exists())

    def test_delete_requires_post(self):
        response = self.client.get(reverse("vault:delete", args=[self.entry.pk]))
        self.assertEqual(response.status_code, 405)

    def test_search_reads_encrypted_details(self):
        row = '<td class="item-name">Joint checking</td>'

        response = self.client.get(reverse("vault:category", args=["banks"]), {"q": "4821"})
        self.assertContains(response, row, html=False)

        response = self.client.get(reverse("vault:category", args=["banks"]), {"q": "zzzz"})
        self.assertNotContains(response, row, html=False)

    def test_entries_are_scoped_to_the_signed_in_user(self):
        other = User.objects.create_user(email="other@example.com", password=self.password)
        other_entry = VaultEntry.objects.create(
            user=other,
            category="banks",
            name="Someone else's account",
            detail="Not yours",
        )

        response = self.client.get(reverse("vault:overview"))
        self.assertNotContains(response, "Someone else's account")

        response = self.client.get(reverse("vault:edit", args=[other_entry.pk]))
        self.assertEqual(response.status_code, 404)

        response = self.client.post(reverse("vault:delete", args=[other_entry.pk]))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(VaultEntry.objects.filter(pk=other_entry.pk).exists())

    def test_seed_only_when_vault_is_empty(self):
        VaultEntry.objects.all().delete()

        response = self.client.post(reverse("vault:seed"))
        self.assertRedirects(response, reverse("vault:overview"))
        self.assertEqual(VaultEntry.objects.filter(user=self.user).count(), 8)

        self.client.post(reverse("vault:seed"))
        self.assertEqual(VaultEntry.objects.filter(user=self.user).count(), 8)


class DesignatedPeopleTests(TestCase):
    password = "CorrectHorseBatteryStaple42"

    def setUp(self):
        self.user = User.objects.create_user(email="sam@example.com", password=self.password)
        self.client.force_login(self.user)

    def person_data(self, **overrides):
        data = {
            "full_name": "Jamie Reed",
            "email": "jamie@example.com",
            "relationship": "Daughter",
            "categories": ["banks", "wills"],
            "note": "Call first.",
        }
        data.update(overrides)
        return data

    def test_people_pages_render(self):
        self.assertEqual(self.client.get(reverse("vault:people")).status_code, 200)
        self.assertEqual(self.client.get(reverse("vault:person_add")).status_code, 200)

        person = DesignatedPerson.objects.create(
            user=self.user,
            full_name="Jamie Reed",
            email="jamie@example.com",
            categories=["banks"],
        )
        self.assertEqual(self.client.get(reverse("vault:person_edit", args=[person.pk])).status_code, 200)

    def test_add_person(self):
        response = self.client.post(reverse("vault:person_add"), self.person_data())

        self.assertRedirects(response, reverse("vault:people"))
        person = DesignatedPerson.objects.get(user=self.user)
        self.assertEqual(person.categories, ["banks", "wills"])
        self.assertEqual(person.access_labels, ["Banks", "Wills & papers"])

    def test_invalid_drawer_is_rejected(self):
        response = self.client.post(
            reverse("vault:person_add"),
            self.person_data(categories=["not-a-drawer"]),
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(DesignatedPerson.objects.filter(user=self.user).exists())

    def test_edit_and_delete_person(self):
        person = DesignatedPerson.objects.create(
            user=self.user,
            full_name="Jamie Reed",
            email="jamie@example.com",
            categories=["banks"],
        )

        response = self.client.post(
            reverse("vault:person_edit", args=[person.pk]),
            self.person_data(relationship="Daughter", categories=["banks", "stories"]),
        )
        self.assertRedirects(response, reverse("vault:people"))
        person.refresh_from_db()
        self.assertEqual(person.categories, ["banks", "stories"])

        response = self.client.post(reverse("vault:person_delete", args=[person.pk]))
        self.assertRedirects(response, reverse("vault:people"))
        self.assertFalse(DesignatedPerson.objects.filter(pk=person.pk).exists())

    def test_person_note_is_encrypted(self):
        plaintext = "Call first, then Jamie."
        person = DesignatedPerson.objects.create(
            user=self.user,
            full_name="Jamie Reed",
            email="jamie@example.com",
            note=plaintext,
        )

        with connection.cursor() as cursor:
            cursor.execute("SELECT note FROM vault_designatedperson WHERE id = %s", [person.pk])
            raw = cursor.fetchone()[0]

        self.assertNotEqual(raw, plaintext)
        self.assertNotIn(plaintext, str(raw))
        self.assertEqual(DesignatedPerson.objects.get(pk=person.pk).note, plaintext)

    def test_someone_elses_person_is_not_editable(self):
        other = User.objects.create_user(email="other@example.com", password=self.password)
        person = DesignatedPerson.objects.create(
            user=other,
            full_name="Someone else",
            email="other@example.com",
        )

        self.assertEqual(self.client.get(reverse("vault:person_edit", args=[person.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("vault:person_delete", args=[person.pk])).status_code, 404)
        self.assertTrue(DesignatedPerson.objects.filter(pk=person.pk).exists())

    def test_overview_shows_designated_person(self):
        DesignatedPerson.objects.create(
            user=self.user,
            full_name="Jamie Reed",
            email="jamie@example.com",
            relationship="Daughter",
            categories=["banks"],
        )

        response = self.client.get(reverse("vault:overview"))
        self.assertContains(response, "Jamie Reed")
        self.assertContains(response, "Planned")

    def test_people_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse("vault:people"))
        self.assertEqual(response.status_code, 302)


class AttachmentTests(TestCase):
    password = "CorrectHorseBatteryStaple42"

    @classmethod
    def setUpClass(cls):
        cls._media = tempfile.TemporaryDirectory()
        cls._override = override_settings(MEDIA_ROOT=cls._media.name)
        cls._override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls._override.disable()
        cls._media.cleanup()

    def setUp(self):
        self.user = User.objects.create_user(email="sam@example.com", password=self.password)
        self.client.force_login(self.user)
        self.entry = VaultEntry.objects.create(
            user=self.user,
            category="documents",
            name="Deed",
            detail="118 Alder Street",
        )

    def upload(self, name="note.txt", content=b"Very secret contents", content_type="text/plain"):
        return self.client.post(
            reverse("vault:attachment_upload", args=[self.entry.pk]),
            {"file": SimpleUploadedFile(name, content, content_type=content_type)},
        )

    def add_with_attachments(self, files, name="New record"):
        return self.client.post(
            reverse("vault:add"),
            {
                "category": "documents",
                "name": name,
                "detail": "Added with files",
                "attachments": files,
            },
        )

    def test_add_record_can_include_multiple_attachments(self):
        response = self.add_with_attachments(
            [
                SimpleUploadedFile("one.txt", b"first file", content_type="text/plain"),
                SimpleUploadedFile("two.txt", b"second file", content_type="text/plain"),
            ]
        )

        self.assertRedirects(response, reverse("vault:category", args=["documents"]))
        entry = VaultEntry.objects.get(user=self.user, name="New record")
        self.assertEqual(entry.attachments.count(), 2)
        self.assertEqual(
            AuditEvent.objects.filter(
                user=self.user,
                action=AuditEvent.Action.ATTACHMENT_UPLOAD,
            ).count(),
            2,
        )

        for attachment in entry.attachments.all():
            raw = Path(attachment.file.path).read_bytes()
            self.assertNotIn(b"file", raw)

    @patch("vault.views.scan_bytes", side_effect=MalwareDetected("Eicar-Test"))
    def test_add_record_rejects_malware_before_creating(self, scan):
        response = self.add_with_attachments(
            [SimpleUploadedFile("bad.txt", b"infected", content_type="text/plain")]
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "rejected by the malware scanner")
        self.assertFalse(VaultEntry.objects.filter(user=self.user, name="New record").exists())

    def test_add_record_rejects_spoofed_attachment_before_creating(self):
        response = self.add_with_attachments(
            [SimpleUploadedFile("fake.pdf", b"not a pdf", content_type="application/pdf")]
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(VaultEntry.objects.filter(user=self.user, name="New record").exists())
        self.assertFalse(VaultAttachment.objects.filter(entry__name="New record").exists())

    def test_upload_stores_an_encrypted_file(self):
        response = self.upload()
        self.assertRedirects(response, reverse("vault:edit", args=[self.entry.pk]))

        attachment = VaultAttachment.objects.get(entry=self.entry)
        self.assertEqual(attachment.original_name, "note.txt")
        self.assertEqual(attachment.content_type, "text/plain")
        self.assertEqual(attachment.size, len(b"Very secret contents"))

        raw = Path(attachment.file.path).read_bytes()
        self.assertNotIn(b"Very secret contents", raw)
        self.assertNotEqual(raw, b"Very secret contents")

        self.assertTrue(
            AuditEvent.objects.filter(
                user=self.user,
                action=AuditEvent.Action.ATTACHMENT_UPLOAD,
            ).exists()
        )

        edit_page = self.client.get(reverse("vault:edit", args=[self.entry.pk]))
        self.assertContains(edit_page, "Attachments")
        self.assertContains(edit_page, "note.txt")

        category_page = self.client.get(reverse("vault:category", args=["documents"]))
        self.assertContains(category_page, "1 attachment")

    def test_download_returns_the_original_bytes(self):
        self.upload()
        attachment = VaultAttachment.objects.get(entry=self.entry)

        response = self.client.get(reverse("vault:attachment_download", args=[attachment.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b"".join(response.streaming_content), b"Very secret contents")
        self.assertIn("attachment;", response["Content-Disposition"])
        self.assertIn("note.txt", response["Content-Disposition"])
        self.assertEqual(response["Cache-Control"], "private, no-store")

        self.assertTrue(
            AuditEvent.objects.filter(
                user=self.user,
                action=AuditEvent.Action.ATTACHMENT_DOWNLOAD,
            ).exists()
        )

    def test_other_users_cannot_access_the_file(self):
        self.upload()
        attachment = VaultAttachment.objects.get(entry=self.entry)

        other = User.objects.create_user(email="other@example.com", password=self.password)
        self.client.force_login(other)

        self.assertEqual(
            self.client.get(reverse("vault:attachment_download", args=[attachment.pk])).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(reverse("vault:attachment_delete", args=[attachment.pk])).status_code,
            404,
        )
        self.assertTrue(VaultAttachment.objects.filter(pk=attachment.pk).exists())

    def test_invalid_extension_is_rejected(self):
        response = self.upload(name="malware.exe", content=b"nope", content_type="application/octet-stream")

        self.assertRedirects(response, reverse("vault:edit", args=[self.entry.pk]))
        self.assertFalse(VaultAttachment.objects.filter(entry=self.entry).exists())

    @override_settings(MAX_ATTACHMENT_SIZE=5)
    def test_oversized_file_is_rejected(self):
        self.upload(content=b"too large")

        self.assertFalse(VaultAttachment.objects.filter(entry=self.entry).exists())

    @patch("vault.views.scan_bytes", side_effect=MalwareDetected("Eicar-Test"))
    def test_malware_is_rejected(self, scan):
        response = self.upload()

        self.assertRedirects(response, reverse("vault:edit", args=[self.entry.pk]))
        self.assertFalse(VaultAttachment.objects.filter(entry=self.entry).exists())

    @patch("vault.views.scan_bytes", side_effect=UploadScanError("scanner down"))
    def test_scanner_failure_is_closed(self, scan):
        response = self.upload()

        self.assertRedirects(response, reverse("vault:edit", args=[self.entry.pk]))
        self.assertFalse(VaultAttachment.objects.filter(entry=self.entry).exists())

    def test_spoofed_file_signature_is_rejected(self):
        self.upload(name="fake.pdf", content=b"not really a pdf", content_type="application/pdf")
        self.assertFalse(VaultAttachment.objects.filter(entry=self.entry).exists())

    def test_mismatched_signature_is_rejected(self):
        self.upload(
            name="image.jpg",
            content=b"\x89PNG\r\n\x1a\nnot a jpeg",
            content_type="image/jpeg",
        )
        self.assertFalse(VaultAttachment.objects.filter(entry=self.entry).exists())

    def test_delete_removes_the_record_and_file(self):
        self.upload()
        attachment = VaultAttachment.objects.get(entry=self.entry)
        path = Path(attachment.file.path)
        self.assertTrue(path.exists())

        response = self.client.post(reverse("vault:attachment_delete", args=[attachment.pk]))
        self.assertRedirects(response, reverse("vault:edit", args=[self.entry.pk]))
        self.assertFalse(VaultAttachment.objects.filter(pk=attachment.pk).exists())
        self.assertFalse(path.exists())
        self.assertTrue(
            AuditEvent.objects.filter(
                user=self.user,
                action=AuditEvent.Action.ATTACHMENT_DELETE,
            ).exists()
        )

    def test_deleting_the_entry_removes_its_files(self):
        self.upload()
        attachment = VaultAttachment.objects.get(entry=self.entry)
        path = Path(attachment.file.path)
        self.assertTrue(path.exists())

        self.entry.delete()

        self.assertFalse(VaultAttachment.objects.filter(pk=attachment.pk).exists())
        self.assertFalse(path.exists())
