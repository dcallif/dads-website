from uuid import uuid4

from django.conf import settings
from django.db import models

from vault.fields import EncryptedTextField
from vault.models import DesignatedPerson


def evidence_path(instance, filename):
    return f"release/{instance.release_request_id}/{uuid4().hex}.enc"


class ReleasePlan(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="release_plan",
    )
    armed = models.BooleanField(default=False)
    instructions = EncryptedTextField(blank=True)
    verification_contact = models.CharField(max_length=200, blank=True)
    armed_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Release plan for {self.user.email}"


class ReleaseRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending review"
        APPROVED = "approved", "Approved"
        DENIED = "denied", "Denied"
        CANCELLED = "cancelled", "Cancelled"
        EXPIRED = "expired", "Expired"

    plan = models.ForeignKey(ReleasePlan, on_delete=models.CASCADE, related_name="requests")
    designated_person = models.ForeignKey(
        DesignatedPerson,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="release_requests",
    )
    requester_email = models.EmailField()
    message = EncryptedTextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    identity_verified = models.BooleanField(
        default=False,
        help_text="Confirm the requester's identity manually using docs/manual-release-review.md.",
    )
    evidence_reviewed = models.BooleanField(
        default=False,
        help_text="Confirm every supporting document was reviewed.",
    )
    verification_reference = models.CharField(
        max_length=255,
        blank=True,
        help_text="Certificate number, contact, case number, or other audit reference.",
    )
    review_notes = EncryptedTextField(
        blank=True,
        help_text="What was checked and who was contacted. Do not paste full documents.",
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_release_requests",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    access_expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Release request #{self.pk} for {self.plan.user.email}"


class ReleaseEvidence(models.Model):
    release_request = models.ForeignKey(
        ReleaseRequest,
        on_delete=models.CASCADE,
        related_name="evidence",
    )
    file = models.FileField(upload_to=evidence_path)
    original_name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    size = models.PositiveBigIntegerField()
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self):
        return self.original_name
