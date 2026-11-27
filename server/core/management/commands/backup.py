import hashlib
import json
import os
import subprocess
import tempfile
import zipfile
from pathlib import Path

from cryptography.fernet import Fernet
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.utils import timezone


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class Command(BaseCommand):
    help = "Create an encrypted database and media backup, then prune old backups."

    def add_arguments(self, parser):
        parser.add_argument("--output", help="Directory for the archive (default: settings.BACKUP_DIR).")
        parser.add_argument("--keep", type=int, help="Number of archives to retain (default: settings.BACKUP_KEEP).")
        parser.add_argument("--skip-media", action="store_true", help="Do not include uploaded files.")

    def handle(self, *args, **options):
        output_dir = Path(options["output"] or settings.BACKUP_DIR)
        output_dir.mkdir(parents=True, exist_ok=True)

        keep = options["keep"] or settings.BACKUP_KEEP
        if keep < 1:
            raise CommandError("--keep must be at least 1.")

        stamp = timezone.now().strftime("%Y%m%d-%H%M%S-%f")
        archive_base = output_dir / f"vault-backup-{stamp}.zip"

        with tempfile.TemporaryDirectory() as temporary:
            temporary = Path(temporary)
            database_file = temporary / (
                "db.sqlite3" if connection.vendor == "sqlite" else "database.dump"
            )
            self._dump_database(database_file)

            manifest = {
                "created_at": timezone.now().isoformat(),
                "database_vendor": connection.vendor,
                "database_file": database_file.name,
                "database_bytes": database_file.stat().st_size,
                "database_sha256": _sha256(database_file),
                "media_files": 0,
                "media_bytes": 0,
            }

            with zipfile.ZipFile(archive_base, "w", zipfile.ZIP_DEFLATED) as archive:
                archive.write(database_file, database_file.name)

                if not options["skip_media"]:
                    media_root = Path(settings.MEDIA_ROOT)
                    if media_root.exists():
                        for path in sorted(media_root.rglob("*")):
                            if not path.is_file():
                                continue
                            arcname = Path("media") / path.relative_to(media_root)
                            archive.write(path, arcname.as_posix())
                            manifest["media_files"] += 1
                            manifest["media_bytes"] += path.stat().st_size

                archive.writestr("manifest.json", json.dumps(manifest, indent=2))

        key = settings.BACKUP_ENCRYPTION_KEY
        if key:
            try:
                encrypted = Fernet(key.encode()).encrypt(archive_base.read_bytes())
            except (TypeError, ValueError) as exc:
                archive_base.unlink(missing_ok=True)
                raise CommandError("BACKUP_ENCRYPTION_KEY is not a valid Fernet key.") from exc
            final_path = output_dir / f"{archive_base.name}.fernet"
            final_path.write_bytes(encrypted)
            archive_base.unlink()
            self.stdout.write("Backup encrypted with BACKUP_ENCRYPTION_KEY.")
        else:
            final_path = archive_base
            self.stderr.write(
                self.style.WARNING(
                    "Backup is not encrypted. Set BACKUP_ENCRYPTION_KEY before storing it off-site."
                )
            )

        self._prune(output_dir, keep)
        self.stdout.write(
            self.style.SUCCESS(
                f"Backup written: {final_path} "
                f"({manifest['media_files']} media files, "
                f"{manifest['database_bytes']} database bytes)."
            )
        )

    def _dump_database(self, destination):
        if connection.vendor == "sqlite":
            connection.ensure_connection()
            destination.unlink(missing_ok=True)
            escaped = str(destination).replace("'", "''")
            with connection.cursor() as cursor:
                cursor.execute(f"VACUUM INTO '{escaped}'")
            return

        if connection.vendor == "postgresql":
            settings_dict = connection.settings_dict
            command = [
                "pg_dump",
                "--format=custom",
                "--no-owner",
                "--no-privileges",
                "--file",
                str(destination),
            ]
            if settings_dict.get("HOST"):
                command.extend(["--host", settings_dict["HOST"]])
            if settings_dict.get("PORT"):
                command.extend(["--port", str(settings_dict["PORT"])])
            if settings_dict.get("USER"):
                command.extend(["--username", settings_dict["USER"]])
            command.append(settings_dict["NAME"])

            environment = os.environ.copy()
            if settings_dict.get("PASSWORD"):
                environment["PGPASSWORD"] = settings_dict["PASSWORD"]

            try:
                subprocess.run(
                    command,
                    check=True,
                    capture_output=True,
                    text=True,
                    env=environment,
                )
            except FileNotFoundError as exc:
                raise CommandError("pg_dump is not installed in this environment.") from exc
            except subprocess.CalledProcessError as exc:
                raise CommandError(f"pg_dump failed: {exc.stderr.strip()}") from exc
            return

        raise CommandError(f"Unsupported database vendor: {connection.vendor}")

    def _prune(self, output_dir, keep):
        archives = sorted(output_dir.glob("vault-backup-*"))
        for old in archives[:-keep]:
            if old.is_file():
                old.unlink()
