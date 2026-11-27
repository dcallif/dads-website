from uuid import uuid4

from django.conf import settings
from django.db import models

from .categories import CATEGORIES, CATEGORY_CHOICES
from .fields import EncryptedTextField


def attachment_path(instance, filename):
    return f"vault/{instance.user_id}/{uuid4().hex}.enc"


class VaultEntry(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="vault_entries")
    category = models.CharField(max_length=32, choices=CATEGORY_CHOICES)
    name = models.CharField(max_length=120)
    detail = EncryptedTextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [models.Index(fields=["user", "category"])]
        verbose_name_plural = "vault entries"

    def __str__(self):
        return self.name


class DesignatedPerson(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="designated_people")
    full_name = models.CharField(max_length=150)
    email = models.EmailField()
    relationship = models.CharField(max_length=100, blank=True)
    note = EncryptedTextField(blank=True)
    categories = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["full_name"]
        indexes = [models.Index(fields=["user"])]
        verbose_name_plural = "designated people"

    def __str__(self):
        return self.full_name

    @property
    def initials(self):
        parts = self.full_name.split()
        if not parts:
            return "?"
        if len(parts) == 1:
            return parts[0][:2].upper()
        return (parts[0][0] + parts[-1][0]).upper()

    @property
    def access_labels(self):
        return [CATEGORIES[key]["name"] for key in (self.categories or []) if key in CATEGORIES]


class VaultAttachment(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="vault_attachments")
    entry = models.ForeignKey(VaultEntry, on_delete=models.CASCADE, related_name="attachments")
    file = models.FileField(upload_to=attachment_path)
    original_name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    size = models.PositiveBigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user"])]

    def __str__(self):
        return self.original_name
