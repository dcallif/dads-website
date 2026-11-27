import json
import logging
from datetime import date
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from cryptography.fernet import InvalidToken
from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from auditlog.models import AuditEvent, record_event
from release.models import ReleasePlan
from vault.crypto import decrypt_bytes
from vault.models import DesignatedPerson
from vault.navigation import navigation

from .account_forms import DeleteAccountForm, ExportDataForm
from .models import User


logger = logging.getLogger(__name__)


def _payload(user):
    plan = ReleasePlan.objects.filter(user=user).first()
    entries = []
    for entry in user.vault_entries.prefetch_related("attachments").order_by("category", "-updated_at"):
        attachments = []
        for attachment in entry.attachments.all():
            attachments.append(
                {
                    "original_name": attachment.original_name,
                    "content_type": attachment.content_type,
                    "size": attachment.size,
                    "created_at": attachment.created_at.isoformat(),
                    "archive_path": f"attachments/{entry.pk}/{attachment.pk}-{Path(attachment.original_name).name or 'file'}",
                }
            )
        entries.append(
            {
                "category": entry.category,
                "category_label": entry.get_category_display(),
                "name": entry.name,
                "detail": entry.detail,
                "created_at": entry.created_at.isoformat(),
                "updated_at": entry.updated_at.isoformat(),
                "attachments": attachments,
            }
        )

    people = [
        {
            "full_name": person.full_name,
            "email": person.email,
            "relationship": person.relationship,
            "note": person.note,
            "categories": person.categories,
            "access_labels": person.access_labels,
            "created_at": person.created_at.isoformat(),
            "updated_at": person.updated_at.isoformat(),
        }
        for person in DesignatedPerson.objects.filter(user=user)
    ]

    requests = [
        {
            "id": release_request.pk,
            "requester_email": release_request.requester_email,
            "message": release_request.message,
            "status": release_request.status,
            "created_at": release_request.created_at.isoformat(),
            "reviewed_at": release_request.reviewed_at.isoformat() if release_request.reviewed_at else None,
            "access_expires_at": release_request.access_expires_at.isoformat() if release_request.access_expires_at else None,
            "evidence": [
                {
                    "original_name": evidence.original_name,
                    "content_type": evidence.content_type,
                    "size": evidence.size,
                    "uploaded_at": evidence.uploaded_at.isoformat(),
                }
                for evidence in release_request.evidence.all()
            ],
        }
        for release_request in plan.requests.all()
    ] if plan else []

    return {
        "exported_at": timezone.now().isoformat(),
        "account": {
            "email": user.email,
            "full_name": user.full_name,
            "date_joined": user.date_joined.isoformat(),
        },
        "vault_entries": entries,
        "designated_people": people,
        "release_plan": {
            "armed": plan.armed,
            "armed_at": plan.armed_at.isoformat() if plan.armed_at else None,
            "instructions": plan.instructions,
            "verification_contact": plan.verification_contact,
            "updated_at": plan.updated_at.isoformat(),
        } if plan else None,
        "release_requests": requests,
        "audit_events": [
            {
                "action": event.action,
                "summary": event.summary,
                "created_at": event.created_at.isoformat(),
                "ip_address": event.ip_address,
            }
            for event in AuditEvent.objects.filter(user=user)
        ],
    }


def _write_attachments(archive, user):
    for entry in user.vault_entries.prefetch_related("attachments"):
        for attachment in entry.attachments.all():
            try:
                with attachment.file.open("rb") as stored:
                    data = decrypt_bytes(stored.read())
            except (InvalidToken, FileNotFoundError):
                logger.warning("Could not read attachment %s for export", attachment.pk)
                continue
            except Exception:
                logger.exception("Unexpected error reading attachment %s for export", attachment.pk)
                continue
            name = Path(attachment.original_name).name or "file"
            archive.writestr(f"attachments/{entry.pk}/{attachment.pk}-{name}", data)


@login_required
def account(request):
    return render(
        request,
        "accounts/account.html",
        {
            **navigation(request.user),
            "current_section": "account",
            "export_form": ExportDataForm(request.user, prefix="export"),
            "delete_form": DeleteAccountForm(request.user, prefix="delete"),
        },
    )


@login_required
@require_POST
def export_data(request):
    form = ExportDataForm(request.user, request.POST, prefix="export")
    if not form.is_valid():
        messages.error(request, "The password did not match, so no export was created.")
        return redirect("accounts:account")

    buffer = BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
        archive.writestr("account.json", json.dumps(_payload(request.user), indent=2, default=str))
        _write_attachments(archive, request.user)

    record_event(request, AuditEvent.Action.ACCOUNT_EXPORTED, "Exported account data")
    response = HttpResponse(buffer.getvalue(), content_type="application/zip")
    response["Content-Disposition"] = (
        f'attachment; filename="vault-export-{date.today().isoformat()}.zip"'
    )
    response["Cache-Control"] = "no-store"
    response["Referrer-Policy"] = "no-referrer"
    return response


@login_required
@require_POST
def delete_account(request):
    user = request.user
    form = DeleteAccountForm(user, request.POST, prefix="delete")
    if not form.is_valid():
        messages.error(request, "The password or confirmation did not match. Nothing was deleted.")
        return redirect("accounts:account")

    if user.is_superuser and User.objects.filter(is_superuser=True, is_active=True).count() <= 1:
        messages.error(request, "The last superuser cannot delete their account.")
        return redirect("accounts:account")

    logout(request)
    AuditEvent.objects.filter(user=user).delete()
    user.delete()
    record_event(request, AuditEvent.Action.ACCOUNT_DELETED, "Deleted an account", user=None)

    return render(request, "accounts/account_deleted.html")
