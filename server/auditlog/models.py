import ipaddress
import logging

from django.conf import settings
from django.db import models

logger = logging.getLogger(__name__)


class AuditEvent(models.Model):
    class Action(models.TextChoices):
        LOGIN = "login", "Signed in"
        LOGOUT = "logout", "Signed out"
        VAULT_VIEW = "vault.view", "Viewed the vault"
        ENTRY_CREATE = "entry.create", "Added a record"
        ENTRY_UPDATE = "entry.update", "Updated a record"
        ENTRY_DELETE = "entry.delete", "Deleted a record"
        SEED = "vault.seed", "Loaded sample records"
        PERSON_CREATE = "person.create", "Added a designated person"
        PERSON_UPDATE = "person.update", "Updated a designated person"
        PERSON_DELETE = "person.delete", "Removed a designated person"
        ATTACHMENT_UPLOAD = "attachment.upload", "Uploaded an attachment"
        ATTACHMENT_DOWNLOAD = "attachment.download", "Downloaded an attachment"
        ATTACHMENT_DELETE = "attachment.delete", "Deleted an attachment"
        EMAIL_VERIFIED = "email.verified", "Verified email"
        PASSWORD_RESET = "password.reset", "Reset password"
        MFA_ENABLED = "mfa.enabled", "Enabled two-factor authentication"
        MFA_DISABLED = "mfa.disabled", "Disabled two-factor authentication"
        MFA_RECOVERY_GENERATED = "mfa.recovery_generated", "Generated MFA recovery codes"
        MFA_RECOVERY_USED = "mfa.recovery_used", "Used an MFA recovery code"
        PASSWORD_CHANGED = "password.changed", "Changed account password"
        SESSIONS_REVOKED = "sessions.revoked", "Signed out other sessions"
        ACCOUNT_EXPORTED = "account.exported", "Exported account data"
        ACCOUNT_DELETED = "account.deleted", "Deleted an account"
        RELEASE_ARMED = "release.armed", "Armed the release plan"
        RELEASE_DISARMED = "release.disarmed", "Disarmed the release plan"
        RELEASE_REQUESTED = "release.requested", "Received a release request"
        RELEASE_APPROVED = "release.approved", "Approved a release request"
        RELEASE_DENIED = "release.denied", "Denied a release request"
        RELEASE_ACCESSED = "release.accessed", "Opened release access"
        RELEASE_ATTACHMENT_DOWNLOADED = "release.attachment", "Downloaded a released attachment"
        RELEASE_EXPIRED = "release.expired", "Expired a release request"
        RELEASE_EVIDENCE_UPLOADED = "release.evidence_uploaded", "Uploaded release evidence"
        RELEASE_EVIDENCE_DOWNLOADED = "release.evidence_downloaded", "Downloaded release evidence"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_events",
    )
    action = models.CharField(max_length=32, choices=Action.choices)
    summary = models.CharField(max_length=255)
    target_type = models.CharField(max_length=50, blank=True)
    target_id = models.CharField(max_length=64, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "-created_at"])]
        verbose_name = "audit event"

    def __str__(self):
        return f"{self.get_action_display()}: {self.summary}"


def _client_ip(request):
    raw = request.META.get("REMOTE_ADDR")
    if not raw:
        return None
    try:
        ipaddress.ip_address(raw)
    except ValueError:
        return None
    return raw


def record_event(request, action, summary, *, user=None, target=None):
    """Write an audit event. Never let logging break the user's action."""
    if user is None and request is not None:
        request_user = getattr(request, "user", None)
        if request_user is not None and request_user.is_authenticated:
            user = request_user

    target_type = target.__class__.__name__ if target is not None else ""
    target_id = str(target.pk) if target is not None and target.pk else ""

    try:
        AuditEvent.objects.create(
            user=user,
            action=action,
            summary=summary[:255],
            target_type=target_type,
            target_id=target_id,
            ip_address=_client_ip(request) if request is not None else None,
            user_agent=(request.META.get("HTTP_USER_AGENT", "")[:255] if request is not None else ""),
        )
    except Exception:
        logger.exception("Could not write audit event for action %s", action)
