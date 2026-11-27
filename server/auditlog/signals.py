from django.contrib.auth.signals import user_logged_in, user_logged_out
from django.dispatch import receiver

from .models import AuditEvent, record_event


@receiver(user_logged_in)
def log_login(sender, request, user, **kwargs):
    record_event(request, AuditEvent.Action.LOGIN, "Signed in", user=user)


@receiver(user_logged_out)
def log_logout(sender, request, user, **kwargs):
    if user is not None:
        record_event(request, AuditEvent.Action.LOGOUT, "Signed out", user=user)
