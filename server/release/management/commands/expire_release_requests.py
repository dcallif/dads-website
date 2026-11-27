import logging

from django.core.management.base import BaseCommand
from django.utils import timezone

from auditlog.models import AuditEvent, record_event
from release.emails import send_expiry_email
from release.models import ReleaseRequest

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Mark approved release links as expired and notify requesters."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--no-email", action="store_true")

    def handle(self, *args, **options):
        now = timezone.now()
        queryset = (
            ReleaseRequest.objects.select_related("plan__user", "designated_person")
            .filter(
                status=ReleaseRequest.Status.APPROVED,
                access_expires_at__isnull=False,
                access_expires_at__lte=now,
            )
        )

        expired = 0
        emailed = 0
        failures = 0
        for release_request in queryset:
            if options["dry_run"]:
                expired += 1
                continue

            release_request.status = ReleaseRequest.Status.EXPIRED
            release_request.save(update_fields=["status"])
            record_event(
                None,
                AuditEvent.Action.RELEASE_EXPIRED,
                f"Expired release request #{release_request.pk}",
                user=release_request.plan.user,
                target=release_request,
            )
            expired += 1

            if not options["no_email"]:
                try:
                    send_expiry_email(release_request)
                    emailed += 1
                except Exception:
                    failures += 1
                    logger.exception(
                        "Could not send expiry email for release request %s",
                        release_request.pk,
                    )

        prefix = "Would expire" if options["dry_run"] else "Expired"
        self.stdout.write(
            self.style.SUCCESS(
                f"{prefix} {expired} release request(s); emailed {emailed}; failures {failures}."
            )
        )
