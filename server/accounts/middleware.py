from django.shortcuts import redirect
from django_otp.plugins.otp_totp.models import TOTPDevice


class RequireVerifiedEmailMiddleware:
    """Keep signed-in but unverified users out of the vault."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if (
            user is not None
            and user.is_authenticated
            and not user.email_verified
            and (request.path == "/vault" or request.path.startswith("/vault/"))
        ):
            return redirect("accounts:verify_email")
        return self.get_response(request)


class RequireMFAMiddleware:
    """Keep password-only sessions out of the vault when MFA is enabled."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        in_vault = request.path == "/vault" or request.path.startswith("/vault/")

        if user is not None and user.is_authenticated and in_vault:
            is_verified = getattr(user, "is_verified", None)
            has_mfa = TOTPDevice.objects.filter(user=user, confirmed=True).exists()
            if has_mfa and callable(is_verified) and not is_verified():
                return redirect("accounts:mfa_verify")

        return self.get_response(request)
