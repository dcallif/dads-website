from datetime import timedelta

from django.conf import settings
from django.contrib import admin, messages
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html

from auditlog.models import AuditEvent, record_event

from .emails import send_access_email
from .models import ReleaseEvidence, ReleasePlan, ReleaseRequest
from .tokens import make_access_token


class ReleaseEvidenceInline(admin.TabularInline):
    model = ReleaseEvidence
    extra = 0
    can_delete = True
    fields = ("evidence_link", "original_name", "content_type", "size", "uploaded_at")
    readonly_fields = ("evidence_link", "original_name", "content_type", "size", "uploaded_at")

    @admin.display(description="File")
    def evidence_link(self, obj):
        if not obj.pk:
            return "—"
        return format_html(
            '<a href="{}" target="_blank" rel="noopener">Download</a>',
            reverse("release:evidence_download", args=[obj.pk]),
        )

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(ReleasePlan)
class ReleasePlanAdmin(admin.ModelAdmin):
    list_display = ("user", "armed", "armed_at", "updated_at")
    list_filter = ("armed",)
    search_fields = ("user__email",)
    readonly_fields = ("armed_at", "updated_at")


@admin.register(ReleaseRequest)
class ReleaseRequestAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "owner_email",
        "person_name",
        "status",
        "identity_verified",
        "evidence_reviewed",
        "created_at",
    )
    list_filter = ("status", "identity_verified", "evidence_reviewed")
    search_fields = ("plan__user__email", "requester_email", "designated_person__full_name")
    readonly_fields = (
        "status",
        "access_link",
        "created_at",
        "reviewed_at",
        "access_expires_at",
    )
    inlines = (ReleaseEvidenceInline,)
    actions = ("approve_requests", "deny_requests")
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "plan",
                    "designated_person",
                    "requester_email",
                    "message",
                    "status",
                )
            },
        ),
        (
            "Review checklist",
            {
                "description": (
                    "Manual identity verification is the accepted control. "
                    "Follow docs/manual-release-review.md before approving."
                ),
                "fields": (
                    "identity_verified",
                    "evidence_reviewed",
                    "verification_reference",
                    "review_notes",
                    "reviewed_by",
                    "reviewed_at",
                ),
            },
        ),
        ("Access", {"fields": ("access_link", "access_expires_at", "created_at")}),
    )

    @admin.display(description="Owner")
    def owner_email(self, obj):
        return obj.plan.user.email

    @admin.display(description="Requested by")
    def person_name(self, obj):
        if obj.designated_person:
            return f"{obj.designated_person.full_name} ({obj.requester_email})"
        return obj.requester_email

    @admin.display(description="Access link")
    def access_link(self, obj):
        if obj.status != ReleaseRequest.Status.APPROVED or obj.designated_person is None:
            return "—"
        token = make_access_token(obj)
        url = reverse("release:access", args=[token])
        return format_html('<a href="{}" target="_blank" rel="noopener">Open access</a>', url)

    @admin.action(description="Approve and issue time-limited access")
    def approve_requests(self, request, queryset):
        approved = []
        emailed = []
        email_failures = []
        without_evidence = []
        unverified = []
        for release_request in queryset:
            if release_request.status != ReleaseRequest.Status.PENDING:
                continue
            if not release_request.identity_verified or (
                release_request.evidence.exists() and not release_request.evidence_reviewed
            ):
                unverified.append(f"#{release_request.pk}")
                continue
            if not release_request.plan.armed or release_request.designated_person is None:
                self.message_user(
                    request,
                    f"Request #{release_request.pk} was skipped: the plan is disarmed or the person was removed.",
                    messages.ERROR,
                )
                continue

            release_request.status = ReleaseRequest.Status.APPROVED
            release_request.reviewed_by = request.user
            release_request.reviewed_at = timezone.now()
            release_request.access_expires_at = timezone.now() + timedelta(
                days=settings.RELEASE_ACCESS_DAYS
            )
            release_request.save(
                update_fields=["status", "reviewed_by", "reviewed_at", "access_expires_at"]
            )
            record_event(
                request,
                AuditEvent.Action.RELEASE_APPROVED,
                f"Approved release request #{release_request.pk}",
                target=release_request,
            )

            if not release_request.evidence.exists():
                without_evidence.append(f"#{release_request.pk}")

            token = make_access_token(release_request)
            url = request.build_absolute_uri(reverse("release:access", args=[token]))
            approved.append(f"#{release_request.pk}: {url}")

            try:
                send_access_email(release_request, url)
                emailed.append(f"#{release_request.pk}")
            except Exception:
                email_failures.append(f"#{release_request.pk}")

        if approved:
            self.message_user(
                request,
                "Approved. These links expire and can be copied if email fails: "
                + " | ".join(approved),
                messages.WARNING,
            )
        if emailed:
            self.message_user(request, "Access link emailed for: " + ", ".join(emailed))
        if email_failures:
            self.message_user(
                request,
                "Access link email failed for: "
                + ", ".join(email_failures)
                + ". Use the links above instead.",
                messages.ERROR,
            )
        if unverified:
            self.message_user(
                request,
                "Not approved — identity or evidence review is incomplete: "
                + ", ".join(unverified),
                messages.ERROR,
            )
        if without_evidence:
            self.message_user(
                request,
                "Approved without a supporting document: " + ", ".join(without_evidence),
                messages.WARNING,
            )

    @admin.action(description="Deny selected release requests")
    def deny_requests(self, request, queryset):
        for release_request in queryset:
            if release_request.status != ReleaseRequest.Status.PENDING:
                continue
            release_request.status = ReleaseRequest.Status.DENIED
            release_request.reviewed_by = request.user
            release_request.reviewed_at = timezone.now()
            release_request.save(update_fields=["status", "reviewed_by", "reviewed_at"])
            record_event(
                request,
                AuditEvent.Action.RELEASE_DENIED,
                f"Denied release request #{release_request.pk}",
                target=release_request,
            )
        self.message_user(request, "Selected pending requests denied.")
