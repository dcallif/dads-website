import mimetypes
from pathlib import Path

from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError

from .categories import CATEGORY_CHOICES
from .models import DesignatedPerson, VaultEntry
from .upload_validation import validate_upload

ALLOWED_ATTACHMENT_TYPES = {
    ".pdf": {"application/pdf"},
    ".png": {"image/png"},
    ".jpg": {"image/jpeg", "image/jpg"},
    ".jpeg": {"image/jpeg", "image/jpg"},
    ".webp": {"image/webp"},
    ".txt": {"text/plain"},
}


def validate_attachment(upload):
    name = Path(upload.name).name
    extension = Path(name).suffix.lower()

    if extension not in ALLOWED_ATTACHMENT_TYPES:
        raise ValidationError("Use a PDF, PNG, JPEG, WebP, or plain-text file.")

    if upload.size > settings.MAX_ATTACHMENT_SIZE:
        limit_mb = settings.MAX_ATTACHMENT_SIZE // (1024 * 1024)
        raise ValidationError(f"Files must be {limit_mb} MB or smaller.")

    content_type = upload.content_type or mimetypes.guess_type(name)[0] or ""
    if content_type and content_type not in ALLOWED_ATTACHMENT_TYPES[extension]:
        raise ValidationError("The file type does not match its extension.")

    validate_upload(upload, ALLOWED_ATTACHMENT_TYPES)
    return upload


class MultipleFileInput(forms.FileInput):
    allow_multiple_selected = True

    def value_from_datadict(self, data, files, name):
        if hasattr(files, "getlist"):
            return files.getlist(name)
        return super().value_from_datadict(data, files, name)


class MultipleFileField(forms.FileField):
    widget = MultipleFileInput

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput())
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        if not data:
            if self.required:
                raise ValidationError(self.error_messages["required"], code="required")
            return []

        uploads = data if isinstance(data, (list, tuple)) else [data]
        cleaned = []
        for upload in uploads:
            cleaned.append(validate_attachment(super().clean(upload, initial)))
        return cleaned


class VaultEntryForm(forms.ModelForm):
    class Meta:
        model = VaultEntry
        fields = ["category", "name", "detail"]
        labels = {
            "category": "Drawer",
            "name": "Record name",
            "detail": "Details",
        }
        widgets = {
            "category": forms.Select(),
            "name": forms.TextInput(attrs={"placeholder": "e.g. Joint checking", "maxlength": 120}),
            "detail": forms.Textarea(
                attrs={
                    "rows": 3,
                    "placeholder": "e.g. First Colorado Bank · acct •••• 4821",
                }
            ),
        }


class VaultEntryCreateForm(VaultEntryForm):
    attachments = MultipleFileField(
        label="Attachments",
        required=False,
        widget=MultipleFileInput(
            attrs={
                "accept": ".pdf,.png,.jpg,.jpeg,.webp,.txt",
                "multiple": True,
            }
        ),
    )


class VaultAttachmentForm(forms.Form):
    file = forms.FileField(
        label="Add a file",
        widget=forms.ClearableFileInput(attrs={"accept": ".pdf,.png,.jpg,.jpeg,.webp,.txt"}),
    )

    def clean_file(self):
        return validate_attachment(self.cleaned_data["file"])


class DesignatedPersonForm(forms.ModelForm):
    categories = forms.MultipleChoiceField(
        choices=CATEGORY_CHOICES,
        required=False,
        label="Drawers they can access",
        widget=forms.SelectMultiple(attrs={"size": 10}),
    )

    class Meta:
        model = DesignatedPerson
        fields = ["full_name", "email", "relationship", "categories", "note"]
        labels = {
            "full_name": "Full name",
            "email": "Email address",
            "relationship": "Relationship",
            "note": "Notes",
        }
        widgets = {
            "full_name": forms.TextInput(attrs={"placeholder": "e.g. Jamie Reed"}),
            "email": forms.EmailInput(attrs={"placeholder": "jamie@example.com"}),
            "relationship": forms.TextInput(attrs={"placeholder": "e.g. Daughter"}),
            "note": forms.Textarea(
                attrs={
                    "rows": 3,
                    "placeholder": "Anything the family should know about this person.",
                }
            ),
        }
