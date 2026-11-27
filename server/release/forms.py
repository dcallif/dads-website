import mimetypes
from pathlib import Path

from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError

from vault.upload_validation import validate_upload

from .models import ReleasePlan

EVIDENCE_TYPES = {
    ".pdf": {"application/pdf"},
    ".png": {"image/png"},
    ".jpg": {"image/jpeg", "image/jpg"},
    ".jpeg": {"image/jpeg", "image/jpg"},
}


class ReleasePlanForm(forms.ModelForm):
    class Meta:
        model = ReleasePlan
        fields = ["instructions", "verification_contact"]
        labels = {
            "instructions": "Release instructions",
            "verification_contact": "Who should verify the request?",
        }
        widgets = {
            "instructions": forms.Textarea(
                attrs={
                    "rows": 4,
                    "placeholder": "Anything the reviewer should know when the time comes.",
                }
            ),
            "verification_contact": forms.TextInput(
                attrs={"placeholder": "e.g. Harborview Law, M. Ortiz · 555-014-0000"}
            ),
        }


class ReleaseRequestForm(forms.Form):
    owner_email = forms.EmailField(
        label="Vault owner's email",
        widget=forms.EmailInput(attrs={"placeholder": "owner@example.com"}),
    )
    requester_email = forms.EmailField(
        label="Your email",
        widget=forms.EmailInput(attrs={"placeholder": "you@example.com"}),
    )
    message = forms.CharField(
        label="Anything the reviewer should know",
        required=False,
        widget=forms.Textarea(
            attrs={
                "rows": 4,
                "placeholder": "Your relationship, how to reach you, and any context.",
            }
        ),
    )
    evidence = forms.FileField(
        label="Death certificate or supporting document",
        required=False,
        widget=forms.ClearableFileInput(attrs={"accept": ".pdf,.png,.jpg,.jpeg"}),
    )

    def clean_evidence(self):
        upload = self.cleaned_data.get("evidence")
        if upload is None:
            return None

        name = Path(upload.name).name
        extension = Path(name).suffix.lower()
        if extension not in EVIDENCE_TYPES:
            raise ValidationError("Use a PDF, PNG, or JPEG file.")

        if upload.size > settings.MAX_ATTACHMENT_SIZE:
            limit_mb = settings.MAX_ATTACHMENT_SIZE // (1024 * 1024)
            raise ValidationError(f"Files must be {limit_mb} MB or smaller.")

        content_type = upload.content_type or mimetypes.guess_type(name)[0] or ""
        if content_type and content_type not in EVIDENCE_TYPES[extension]:
            raise ValidationError("The file type does not match its extension.")

        validate_upload(upload, EVIDENCE_TYPES)
        return upload

    def clean_owner_email(self):
        return self.cleaned_data["owner_email"].strip().lower()

    def clean_requester_email(self):
        return self.cleaned_data["requester_email"].strip().lower()
