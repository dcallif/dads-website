from django.conf import settings
from django.core.mail import send_mail
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from .tokens import email_verification_token


def verification_url(request, user):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = email_verification_token.make_token(user)
    return request.build_absolute_uri(
        reverse("accounts:verify_email_confirm", kwargs={"uidb64": uid, "token": token})
    )


def send_verification_email(request, user):
    url = verification_url(request, user)
    subject = "Verify your email for YourPersonalInformation"
    message = (
        f"Hello {user.get_full_name()},\n\n"
        "Confirm this email address to finish opening your vault:\n\n"
        f"{url}\n\n"
        "This link expires in three days. If you did not create an account, ignore this email.\n"
    )
    return send_mail(
        subject,
        message,
        settings.DEFAULT_FROM_EMAIL,
        [user.email],
        fail_silently=False,
    )
