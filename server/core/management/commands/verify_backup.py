import hashlib
import json
import sqlite3
import subprocess
import tempfile
import zipfile
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class Command(BaseCommand):
    help = "Verify that a backup archive decrypts, hashes correctly, and can be restored."

    def add_arguments(self, parser):
        parser.add_argument("archive", help="Path to a vault backup (.zip or .zip.fernet).")
        parser.add_argument(
            "--extract-to",
            help="After verification, extract the archive into this directory.",
        )

    def handle(self, *args, **options):
        archive_path = Path(options["archive"])
        if not archive_path.is_file():
            raise CommandError(f"Backup not found: {archive_path}")

        with tempfile.TemporaryDirectory() as temporary:
            temporary = Path(temporary)
            zip_path = archive_path

            if archive_path.name.endswith(".fernet"):
                key = settings.BACKUP_ENCRYPTION_KEY
                if not key:
                    raise CommandError(
                        "This backup is encrypted. Set BACKUP_ENCRYPTION_KEY to verify it."
                    )
                try:
                    decrypted = Fernet(key.encode()).decrypt(archive_path.read_bytes())
                except (InvalidToken, TypeError, ValueError) as exc:
                    raise CommandError("The backup could not be decrypted with this key.") from exc
                zip_path = temporary / "backup.zip"
                zip_path.write_bytes(decrypted)

            try:
                with zipfile.ZipFile(zip_path) as archive:
                    corrupt = archive.testzip()
                    if corrupt:
                        raise CommandError(f"Archive integrity check failed at {corrupt}.")

                    manifest = json.loads(archive.read("manifest.json"))
                    database_name = manifest["database_file"]
                    database_path = temporary / database_name
                    database_path.write_bytes(archive.read(database_name))

                    media_entries = [
                        name for name in archive.namelist() if name.startswith("media/")
                    ]
                    if len(media_entries) != manifest["media_files"]:
                        raise CommandError("Media count in the manifest does not match the archive.")
            except (KeyError, zipfile.BadZipFile, json.JSONDecodeError) as exc:
                raise CommandError(f"Backup archive is not valid: {exc}") from exc

            if _sha256(database_path) != manifest["database_sha256"]:
                raise CommandError("Database checksum does not match the manifest.")

            self._verify_database(database_path, manifest["database_vendor"], manifest)

            if options["extract_to"]:
                extract_to = Path(options["extract_to"])
                extract_to.mkdir(parents=True, exist_ok=True)
                with zipfile.ZipFile(zip_path) as archive:
                    root = extract_to.resolve()
                    for member in archive.namelist():
                        target = (extract_to / member).resolve()
                        if not target.is_relative_to(root):
                            raise CommandError(
                                f"Archive contains an unsafe path: {member}"
                            )
                    archive.extractall(extract_to)
                self.stdout.write(f"Extracted to {extract_to}.")

            self.stdout.write(
                self.style.SUCCESS(
                    f"Backup verified: {manifest['database_vendor']} database, "
                    f"{manifest['media_files']} media files, created {manifest['created_at']}."
                )
            )

    def _verify_database(self, database_path, vendor, manifest):
        if vendor == "sqlite":
            try:
                database = sqlite3.connect(str(database_path))
                try:
                    result = database.execute("PRAGMA integrity_check").fetchone()
                    tables = {
                        row[0]
                        for row in database.execute(
                            "SELECT name FROM sqlite_master WHERE type = 'table'"
                        )
                    }
                finally:
                    database.close()
            except sqlite3.DatabaseError as exc:
                raise CommandError(f"SQLite restore check failed: {exc}") from exc

            if result[0] != "ok":
                raise CommandError(f"SQLite integrity check failed: {result[0]}")
            if "accounts_user" not in tables:
                raise CommandError("Restored database is missing the accounts_user table.")
            return

        if vendor == "postgresql":
            try:
                result = subprocess.run(
                    ["pg_restore", "--list", str(database_path)],
                    check=True,
                    capture_output=True,
                    text=True,
                )
            except FileNotFoundError as exc:
                raise CommandError("pg_restore is not installed in this environment.") from exc
            except subprocess.CalledProcessError as exc:
                raise CommandError(f"pg_restore check failed: {exc.stderr.strip()}") from exc

            if "accounts_user" not in result.stdout:
                raise CommandError("Restored dump does not contain the accounts_user table.")
            return

        raise CommandError(f"Unsupported database vendor in manifest: {vendor}")
