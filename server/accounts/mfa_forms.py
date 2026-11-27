from django import forms
from django.core.exceptions import ValidationError
from django_otp.plugins.otp_static.models import StaticDevice
from django_otp.plugins.otp_totp.models import TOTPDevice

CODE_ATTRS = {
    "autocomplete": "one-time-code",
    "inputmode": "numeric",
    "pattern": "[0-9]*",
    "placeholder": "123456",
}


class TOTPVerifyForm(forms.Form):
    token = forms.CharField(
        label="Authentication or recovery code",
        min_length=6,
        max_length=16,
        widget=forms.TextInput(
            attrs={
                "autocomplete": "one-time-code",
                "inputmode": "text",
                "placeholder": "123456 or ABCD-EFGH",
            }
        ),
    )

    def __init__(self, user, *args, **kwargs):
        self.user = user
        self.device = None
        super().__init__(*args, **kwargs)

    def clean_token(self):
        token = self.cleaned_data["token"].strip()
        normalized = token.replace(" ", "").lower()

        if normalized.isdigit() and len(normalized) == 6:
            for device in TOTPDevice.objects.filter(user=self.user, confirmed=True):
                if device.verify_token(normalized):
                    self.device = device
                    return token

        recovery_value = normalized.replace("-", "")
        for device in StaticDevice.objects.filter(user=self.user, confirmed=True):
            if device.verify_token(recovery_value):
                self.device = device
                return token

        raise ValidationError("That code is not valid. Try the next one.")


class TOTPSetupForm(forms.Form):
    token = forms.CharField(
        label="Authentication code",
        min_length=6,
        max_length=6,
        widget=forms.TextInput(attrs=CODE_ATTRS),
    )

    def __init__(self, device, *args, **kwargs):
        self.device = device
        super().__init__(*args, **kwargs)

    def clean_token(self):
        token = self.cleaned_data["token"].strip().replace(" ", "")
        if not self.device.verify_token(token):
            raise ValidationError("That code is not valid. Check the clock on your device and try again.")
        return token


class PasswordConfirmationForm(forms.Form):
    password = forms.CharField(
        label="Current password",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_password(self):
        password = self.cleaned_data["password"]
        if not self.user.check_password(password):
            raise ValidationError("That password is not correct.")
        return password
