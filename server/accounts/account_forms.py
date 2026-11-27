from django import forms
from django.core.exceptions import ValidationError


class AccountPasswordForm(forms.Form):
    password = forms.CharField(
        label="Confirm your password",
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


class ExportDataForm(AccountPasswordForm):
    pass


class DeleteAccountForm(AccountPasswordForm):
    confirmation = forms.CharField(
        label="Type DELETE to confirm",
        widget=forms.TextInput(attrs={"autocomplete": "off", "placeholder": "DELETE"}),
    )

    def clean_confirmation(self):
        confirmation = self.cleaned_data["confirmation"].strip()
        if confirmation != "DELETE":
            raise ValidationError("Type DELETE exactly to confirm.")
        return confirmation
