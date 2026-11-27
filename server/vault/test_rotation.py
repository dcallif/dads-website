import tempfile
from io import StringIO

from cryptography.fernet import Fernet, InvalidToken
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.db import connection
from django.test import TestCase, override_settings

from accounts.models import User

from .crypto import decrypt_bytes, encrypt_bytes
from .models import DesignatedPerson, VaultAttachment, VaultEntry

OLD_KEY = Fernet.generate_key().decode()
NEW_KEY = Fernet.generate_key().decode()


class KeyRotationTests(TestCase):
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
            email="rotation@example.com",
            password="CorrectHorseBatteryStaple42",
        )

        with override_settings(FIELD_ENCRYPTION_KEY=OLD_KEY, FIELD_ENCRYPTION_OLD_KEYS=[]):
            self.entry = VaultEntry.objects.create(
                user=self.user,
                category="banks",
                name="Joint checking",
                detail="Old encrypted detail",
            )
            self.person = DesignatedPerson.objects.create(
                user=self.user,
                full_name="Jamie Reed",
                email="jamie@example.com",
                note="Old encrypted note",
            )
            self.attachment = VaultAttachment(
                user=self.user,
                entry=self.entry,
                original_name="secret.txt",
                content_type="text/plain",
                size=len(b"Old encrypted file"),
            )
            self.attachment.file.save(
                "secret.enc",
                ContentFile(encrypt_bytes(b"Old encrypted file")),
                save=False,
            )
            self.attachment.save()

    def raw_field(self, table, column, pk):
        with connection.cursor() as cursor:
            cursor.execute(f"SELECT {column} FROM {table} WHERE id = %s", [pk])
            return cursor.fetchone()[0]

    def test_rotation_reencrypts_records_people_and_files(self):
        with override_settings(
            FIELD_ENCRYPTION_KEY=NEW_KEY,
            FIELD_ENCRYPTION_OLD_KEYS=[OLD_KEY],
        ):
            self.assertEqual(VaultEntry.objects.get(pk=self.entry.pk).detail, "Old encrypted detail")

            out = StringIO()
            call_command("rotate_field_key", stdout=out)
            self.assertIn("Rotated 1 records", out.getvalue())
            self.assertIn("1 designated people", out.getvalue())
            self.assertIn("1 attachments", out.getvalue())

        with override_settings(FIELD_ENCRYPTION_KEY=NEW_KEY, FIELD_ENCRYPTION_OLD_KEYS=[]):
            self.assertEqual(VaultEntry.objects.get(pk=self.entry.pk).detail, "Old encrypted detail")
            self.assertEqual(DesignatedPerson.objects.get(pk=self.person.pk).note, "Old encrypted note")

            self.attachment.refresh_from_db()
            with self.attachment.file.open("rb") as stored:
                self.assertEqual(decrypt_bytes(stored.read()), b"Old encrypted file")

        with override_settings(FIELD_ENCRYPTION_KEY=OLD_KEY, FIELD_ENCRYPTION_OLD_KEYS=[]):
            raw_detail = self.raw_field("vault_vaultentry", "detail", self.entry.pk)
            with self.assertRaises(InvalidToken):
                decrypt_bytes(raw_detail.encode())

            self.attachment.refresh_from_db()
            with self.attachment.file.open("rb") as stored:
                with self.assertRaises(InvalidToken):
                    decrypt_bytes(stored.read())

    def test_dry_run_does_not_change_ciphertext(self):
        with override_settings(
            FIELD_ENCRYPTION_KEY=NEW_KEY,
            FIELD_ENCRYPTION_OLD_KEYS=[OLD_KEY],
        ):
            before = self.raw_field("vault_vaultentry", "detail", self.entry.pk)

            out = StringIO()
            call_command("rotate_field_key", dry_run=True, stdout=out)

            after = self.raw_field("vault_vaultentry", "detail", self.entry.pk)

        self.assertEqual(before, after)
        self.assertIn("Would rotate", out.getvalue())
