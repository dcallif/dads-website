from uuid import uuid4

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError

from vault.crypto import decrypt_bytes, encrypt_bytes
from vault.models import DesignatedPerson, VaultAttachment, VaultEntry


class Command(BaseCommand):
    help = (
        "Re-encrypt vault records and attachments with FIELD_ENCRYPTION_KEY. "
        "Set FIELD_ENCRYPTION_OLD_KEYS to any keys still needed for decryption."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Check that every value can be decrypted without rewriting anything.",
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        counts = {"entries": 0, "people": 0, "attachments": 0}
        failures = []

        for entry in VaultEntry.objects.iterator():
            try:
                plaintext = entry.detail
                if not dry_run:
                    entry.detail = plaintext
                    entry.save(update_fields=["detail"])
                counts["entries"] += 1
            except Exception as exc:
                failures.append(f"VaultEntry #{entry.pk}: {exc}")

        for person in DesignatedPerson.objects.iterator():
            try:
                plaintext = person.note
                if not dry_run:
                    person.note = plaintext
                    person.save(update_fields=["note"])
                counts["people"] += 1
            except Exception as exc:
                failures.append(f"DesignatedPerson #{person.pk}: {exc}")

        for attachment in VaultAttachment.objects.iterator():
            old_name = attachment.file.name
            try:
                with attachment.file.open("rb") as stored:
                    plaintext = decrypt_bytes(stored.read())

                if not dry_run:
                    attachment.file.save(
                        f"rotate-{uuid4().hex}.enc",
                        ContentFile(encrypt_bytes(plaintext)),
                        save=False,
                    )
                    new_name = attachment.file.name
                    attachment.save(update_fields=["file"])
                    if old_name and old_name != new_name:
                        attachment.file.storage.delete(old_name)

                counts["attachments"] += 1
            except Exception as exc:
                failures.append(f"VaultAttachment #{attachment.pk}: {exc}")

        prefix = "Would rotate" if dry_run else "Rotated"
        self.stdout.write(
            self.style.SUCCESS(
                f"{prefix} {counts['entries']} records, "
                f"{counts['people']} designated people, "
                f"{counts['attachments']} attachments."
            )
        )

        if failures:
            for failure in failures:
                self.stderr.write(self.style.ERROR(failure))
            raise CommandError(
                "Rotation completed with errors. Fix the listed records and run it again."
            )
