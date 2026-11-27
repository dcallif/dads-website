import logging

from django.contrib import messages
from django.contrib.auth import login, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.views import (
    LoginView,
    PasswordResetConfirmView,
    PasswordResetView,
)
from django.contrib.sessions.models import Session
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from django.views.decorators.http import require_POST
from django_otp.plugins.otp_totp.models import TOTPDevice

from auditlog.models import AuditEvent, record_event

from .emails import send_verification_email
from .forms import EmailAuthenticationForm, RegistrationForm
from .models import User
from .throttle import THROTTLE_MESSAGE, clear_rate_limit, is_rate_limited
from .tokens import email_verification_token

logger = logging.getLogger(__name__)


class VaultLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = EmailAuthenticationForm
    redirect_authenticated_user = True

    def post(self, request, *args, **kwargs):
        email = request.POST.get("username", "").strip().lower()
        if is_rate_limited(request, "login", 10, 300, email):
            form = self.get_form()
            form.add_error(None, THROTTLE_MESSAGE)
            return self.form_invalid(form)
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        clear_rate_limit(
            self.request,
            "login",
            form.cleaned_data.get("username", "").strip().lower(),
        )

        response = super().form_valid(form)
        if not form.cleaned_data.get("remember"):
            self.request.session.set_expiry(0)

        if not self.request.user.email_verified:
            return redirect("accounts:verify_email")

        if TOTPDevice.objects.filter(user=self.request.user, confirmed=True).exists():
            next_url = self.get_redirect_url()
            if next_url:
                self.request.session["mfa_next"] = next_url
            return redirect("accounts:mfa_verify")

        return response


class ThrottledPasswordResetView(PasswordResetView):
    template_name = "accounts/password_reset.html"
    email_template_name = "accounts/password_reset_email.txt"
    subject_template_name = "accounts/password_reset_subject.txt"
    success_url = reverse_lazy("accounts:password_reset_done")

    def post(self, request, *args, **kwargs):
        if is_rate_limited(request, "password_reset", 5, 3600):
            form = self.get_form()
            form.add_error(None, THROTTLE_MESSAGE)
            return self.form_invalid(form)
        return super().post(request, *args, **kwargs)


class VerifiedPasswordResetConfirmView(PasswordResetConfirmView):
    template_name = "accounts/password_reset_confirm.html"
    success_url = reverse_lazy("accounts:password_reset_complete")

    def form_valid(self, form):
        response = super().form_valid(form)

        if self.user and not self.user.email_verified:
            self.user.email_verified = True
            self.user.save(update_fields=["email_verified"])

        record_event(
            self.request,
            AuditEvent.Action.PASSWORD_RESET,
            "Password reset from an email link",
            user=self.user,
        )
        return response


def register(request):
    if request.user.is_authenticated:
        return redirect("vault:overview")

    if request.method == "POST":
        if is_rate_limited(request, "register", 5, 3600):
            form = RegistrationForm(request.POST)
            form.add_error(None, THROTTLE_MESSAGE)
            return render(request, "accounts/register.html", {"form": form})

        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            try:
                send_verification_email(request, user)
                messages.info(request, "Check your email to verify your address.")
            except Exception:
                logger.exception("Could not send verification email to %s", user.email)
                messages.warning(
                    request,
                    "Your account was created, but the verification email could not be sent. "
                    "Use the resend button on the next page.",
                )
            login(request, user)
            return redirect("accounts:verify_email")
    else:
        form = RegistrationForm()

    return render(request, "accounts/register.html", {"form": form})


@login_required
def verify_email(request):
    if request.user.email_verified:
        return redirect("vault:overview")
    return render(request, "accounts/verify_email.html", {"email": request.user.email})


@login_required
@require_POST
def verify_email_resend(request):
    if request.user.email_verified:
        return redirect("vault:overview")

    if is_rate_limited(request, "verify_resend", 3, 600, str(request.user.pk)):
        messages.error(request, "Please wait a few minutes before requesting another email.")
        return redirect("accounts:verify_email")

    try:
        send_verification_email(request, request.user)
        messages.success(request, "A new verification email is on its way.")
    except Exception:
        logger.exception("Could not resend verification email to %s", request.user.email)
        messages.error(request, "The verification email could not be sent. Try again later.")

    return redirect("accounts:verify_email")


@login_required
def password_change(request):
    if request.method == "POST":
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            form.save()
            update_session_auth_hash(request, request.user)
            record_event(request, AuditEvent.Action.PASSWORD_CHANGED, "Changed account password")
            messages.success(request, "Password changed. Other sessions have been signed out.")
            return redirect("accounts:security")
    else:
        form = PasswordChangeForm(request.user)

    return render(
        request,
        "accounts/password_change.html",
        {"form": form, "current_section": "security"},
    )


@login_required
@require_POST
def revoke_sessions(request):
    current_key = request.session.session_key
    deleted = 0

    for session in Session.objects.filter(expire_date__gte=timezone.now()):
        if session.session_key == current_key:
            continue
        try:
            data = session.get_decoded()
        except Exception:
            continue
        if data.get("_auth_user_id") == str(request.user.pk):
            session.delete()
            deleted += 1

    record_event(
        request,
        AuditEvent.Action.SESSIONS_REVOKED,
        f"Signed out {deleted} other session(s)",
    )
    messages.success(request, f"Signed out {deleted} other session(s).")
    return redirect("accounts:security")


def _user_from_uid(uidb64):
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        return User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        return None


def verify_email_confirm(request, uidb64, token):
    user = _user_from_uid(uidb64)

    if user is None or not email_verification_token.check_token(user, token):
        return render(
            request,
            "accounts/verify_email.html",
            {
                "email": "",
                "error": "This verification link is invalid or has expired.",
            },
            status=400,
        )

    if not user.email_verified:
        user.email_verified = True
        user.save(update_fields=["email_verified"])
        record_event(
            request,
            AuditEvent.Action.EMAIL_VERIFIED,
            "Verified email address",
            user=user,
        )
        messages.success(request, "Email verified. Your vault is ready.")
    else:
        messages.info(request, "That email address is already verified.")

    if request.user.is_authenticated and request.user.pk == user.pk:
        return redirect("vault:overview")
    return redirect("accounts:login")
