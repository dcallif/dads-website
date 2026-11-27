import shutil
import tempfile
import unittest
import zipfile
from io import BytesIO, StringIO
from pathlib import Path

from cryptography.fernet import Fernet
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import TransactionTestCase, override_settings

from accounts.models import User
from vault.crypto import encrypt_bytes
from vault.models import VaultAttachment, VaultEntry

BACKUP_KEY = Fernet.generate_key().decode()


class BackupTests(TransactionTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if connection.vendor == "postgresql":
            if not shutil.which("pg_dump") or not shutil.which("pg_restore"):
                raise unittest.SkipTest("PostgreSQL client tools are not installed.")

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        root = Path(self.temporary.name)
        self.backup_dir = root / "backups"
        self.media_dir = root / "media"
        self.media_dir.mkdir()

        self.settings_override = override_settings(
            BACKUP_DIR=str(self.backup_dir),
            MEDIA_ROOT=str(self.media_dir),
            BACKUP_ENCRYPTION_KEY=BACKUP_KEY,
        )
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)

        self.user = User.objects.create_user(
            email="backup@example.com",
            password="CorrectHorseBatteryStaple42",
        )
        self.entry = VaultEntry.objects.create(
            user=self.user,
            category="documents",
            name="Deed",
            detail="Backup detail",
        )
        attachment = VaultAttachment(
            user=self.user,
            entry=self.entry,
            original_name="deed.txt",
            content_type="text/plain",
            size=len(b"Backup media"),
        )
        attachment.file.save(
            "deed.txt",
            ContentFile(encrypt_bytes(b"Backup media")),
            save=False,
        )
        attachment.save()

    def run_backup(self, **options):
        out = StringIO()
        call_command("backup", stdout=out, stderr=StringIO(), **options)
        return list(self.backup_dir.glob("vault-backup-*"))

    def read_archive(self, path):
        if path.name.endswith(".fernet"):
            data = Fernet(BACKUP_KEY.encode()).decrypt(path.read_bytes())
        else:
            data = path.read_bytes()
        return zipfile.ZipFile(BytesIO(data))

    def test_encrypted_backup_verifies_and_contains_media(self):
        archives = self.run_backup()
        self.assertEqual(len(archives), 1)
        archive_path = archives[0]
        self.assertTrue(archive_path.name.endswith(".fernet"))
        self.assertFalse(archive_path.read_bytes().startswith(b"PK"))

        with self.read_archive(archive_path) as archive:
            names = archive.namelist()
            self.assertIn("manifest.json", names)
            self.assertTrue(any(name.startswith("media/") for name in names))

        extract_to = Path(self.temporary.name) / "restore-check"
        out = StringIO()
        call_command(
            "verify_backup",
            str(archive_path),
            extract_to=str(extract_to),
            stdout=out,
        )
        self.assertIn("Backup verified", out.getvalue())
        self.assertTrue((extract_to / "manifest.json").is_file())
        self.assertTrue(any((extract_to / "media").rglob("*")))

    def test_unencrypted_backup_and_retention(self):
        with override_settings(BACKUP_ENCRYPTION_KEY=""):
            self.run_backup(keep=1)
            archives = self.run_backup(keep=1)

        self.assertEqual(len(archives), 1)
        self.assertTrue(archives[0].name.endswith(".zip"))
        self.assertTrue(archives[0].read_bytes().startswith(b"PK"))

        call_command("verify_backup", str(archives[0]), stdout=StringIO())

    def test_corrupt_backup_is_rejected(self):
        archive_path = self.run_backup()[0]
        archive_path.write_bytes(archive_path.read_bytes() + b"corrupt")

        with self.assertRaises(CommandError):
            call_command("verify_backup", str(archive_path), stdout=StringIO())

    def test_invalid_encryption_key_leaves_no_plaintext_archive(self):
        with override_settings(BACKUP_ENCRYPTION_KEY="not-a-fernet-key"):
            with self.assertRaises(CommandError):
                call_command("backup", stdout=StringIO(), stderr=StringIO())

        self.assertFalse(list(self.backup_dir.glob("vault-backup-*")))

    def test_encrypted_backup_cannot_be_verified_without_key(self):
        archive_path = self.run_backup()[0]

        with override_settings(BACKUP_ENCRYPTION_KEY=""):
            with self.assertRaises(CommandError):
                call_command("verify_backup", str(archive_path), stdout=StringIO())
