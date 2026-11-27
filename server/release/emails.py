from django.conf import settings
from django.core.mail import send_mail


def send_expiry_email(release_request):
    person = release_request.designated_person
    name = person.full_name if person else "there"
    owner = release_request.plan.user.get_full_name()
    subject = f"Vault access expired: {owner}"
    message = (
        f"Hello {name},\n\n"
        f"The time-limited access link to {owner}'s vault has expired.\n\n"
        "If you still need access, submit a new release request or contact the "
        "person named as the verification contact.\n"
    )
    return send_mail(
        subject,
        message,
        settings.DEFAULT_FROM_EMAIL,
        [release_request.requester_email],
        fail_silently=False,
    )


def send_access_email(release_request, url):
    owner = release_request.plan.user.get_full_name()
    expires = release_request.access_expires_at
    subject = f"Vault access released: {owner}"
    message = (
        f"Hello {release_request.designated_person.full_name},\n\n"
        f"Access to {owner}'s vault has been released to you.\n\n"
        f"{url}\n\n"
        f"This link expires on {expires:%B %d, %Y at %H:%M}.\n"
        "Only open it on a trusted device, and do not forward it. "
        "If you did not request this, contact the person named as the verification contact.\n"
    )
    return send_mail(
        subject,
        message,
        settings.DEFAULT_FROM_EMAIL,
        [release_request.requester_email],
        fail_silently=False,
    )
