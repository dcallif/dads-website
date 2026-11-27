import base64
from io import BytesIO

import qrcode
import qrcode.image.svg
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django_otp import login as otp_login
from django_otp.middleware import DEVICE_ID_SESSION_KEY
from django_otp.plugins.otp_static.models import StaticDevice
from django_otp.plugins.otp_totp.models import TOTPDevice

from auditlog.models import AuditEvent, record_event
from vault.navigation import navigation

from .mfa_forms import PasswordConfirmationForm, TOTPSetupForm, TOTPVerifyForm
from .recovery import generate_recovery_codes, recovery_code_count
from .throttle import THROTTLE_MESSAGE, clear_rate_limit, is_rate_limited


def _qr_svg(data):
    image = qrcode.make(data, image_factory=qrcode.image.svg.SvgPathImage)
    buffer = BytesIO()
    image.save(buffer)
    svg = buffer.getvalue().decode("utf-8")
    return svg[svg.index("<svg") :]


def _safe_next(request, value):
    if not value:
        return None
    if url_has_allowed_host_and_scheme(value, allowed_hosts={request.get_host()}):
        return value
    return None


@login_required
def security(request):
    context = {
        **navigation(request.user),
        "current_section": "security",
        "mfa_enabled": TOTPDevice.objects.filter(user=request.user, confirmed=True).exists(),
        "password_form": PasswordConfirmationForm(request.user),
        "recovery_codes_remaining": recovery_code_count(request.user),
    }
    return render(request, "accounts/security.html", context)


@login_required
def mfa_setup(request):
    if TOTPDevice.objects.filter(user=request.user, confirmed=True).exists():
        messages.info(request, "Two-factor authentication is already enabled.")
        return redirect("accounts:security")

    device = (
        TOTPDevice.objects.filter(user=request.user, confirmed=False)
        .order_by("-created_at")
        .first()
    )
    if device is None:
        device = TOTPDevice.objects.create(
            user=request.user,
            name="Authenticator app",
            confirmed=False,
        )

    if request.method == "POST":
        form = TOTPSetupForm(device, request.POST)
        if form.is_valid():
            device.confirmed = True
            device.save(update_fields=["confirmed"])
            otp_login(request, device)
            request.session["new_recovery_codes"] = generate_recovery_codes(request.user)
            record_event(request, AuditEvent.Action.MFA_ENABLED, "Enabled two-factor authentication")
            messages.success(request, "Two-factor authentication is on. Save your recovery codes.")
            return redirect("accounts:mfa_recovery_codes")
    else:
        form = TOTPSetupForm(device)

    context = {
        **navigation(request.user),
        "current_section": "security",
        "form": form,
        "device": device,
        "qr_svg": _qr_svg(device.config_url),
        "secret": base64.b32encode(device.bin_key).decode().rstrip("="),
    }
    return render(request, "accounts/mfa_setup.html", context)


@login_required
@require_POST
def mfa_disable(request):
    if (
        TOTPDevice.objects.filter(user=request.user, confirmed=True).exists()
        and not request.user.is_verified()
    ):
        return redirect("accounts:mfa_verify")

    form = PasswordConfirmationForm(request.user, request.POST)
    if form.is_valid():
        TOTPDevice.objects.filter(user=request.user).delete()
        StaticDevice.objects.filter(user=request.user).delete()
        request.session.pop(DEVICE_ID_SESSION_KEY, None)
        record_event(request, AuditEvent.Action.MFA_DISABLED, "Disabled two-factor authentication")
        messages.success(request, "Two-factor authentication is off.")
    else:
        messages.error(request, "The password did not match, so two-factor authentication is still on.")
    return redirect("accounts:security")


@login_required
def mfa_verify(request):
    if not TOTPDevice.objects.filter(user=request.user, confirmed=True).exists():
        return redirect("vault:overview")
    if request.user.is_verified():
        return redirect("vault:overview")

    if request.method == "POST":
        if is_rate_limited(request, "mfa_verify", 10, 300, str(request.user.pk)):
            form = TOTPVerifyForm(request.user, request.POST)
            form.add_error(None, THROTTLE_MESSAGE)
            return render(request, "accounts/mfa_verify.html", {"form": form})

        form = TOTPVerifyForm(request.user, request.POST)
        if form.is_valid():
            otp_login(request, form.device)
            if isinstance(form.device, StaticDevice):
                record_event(
                    request,
                    AuditEvent.Action.MFA_RECOVERY_USED,
                    "Signed in with a recovery code",
                )
                messages.warning(request, "Recovery code used. It will not work again.")
            clear_rate_limit(request, "mfa_verify", str(request.user.pk))
            next_url = _safe_next(request, request.session.pop("mfa_next", ""))
            messages.success(request, "Two-factor verification complete.")
            return redirect(next_url or "vault:overview")
    else:
        form = TOTPVerifyForm(request.user)

    return render(request, "accounts/mfa_verify.html", {"form": form})


@login_required
def mfa_recovery_codes(request):
    if not TOTPDevice.objects.filter(user=request.user, confirmed=True).exists():
        return redirect("accounts:security")

    codes = request.session.pop("new_recovery_codes", None)
    if not codes:
        messages.info(request, "Recovery codes are shown once, when they are generated.")
        return redirect("accounts:security")

    return render(
        request,
        "accounts/mfa_recovery_codes.html",
        {
            **navigation(request.user),
            "current_section": "security",
            "codes": codes,
        },
    )


@login_required
@require_POST
def mfa_recovery_regenerate(request):
    if not TOTPDevice.objects.filter(user=request.user, confirmed=True).exists():
        return redirect("accounts:security")

    form = PasswordConfirmationForm(request.user, request.POST)
    if form.is_valid():
        request.session["new_recovery_codes"] = generate_recovery_codes(request.user)
        record_event(
            request,
            AuditEvent.Action.MFA_RECOVERY_GENERATED,
            "Generated new recovery codes",
        )
        messages.success(request, "New recovery codes generated. The old ones no longer work.")
        return redirect("accounts:mfa_recovery_codes")

    messages.error(request, "The password did not match, so the codes were not changed.")
    return redirect("accounts:security")
