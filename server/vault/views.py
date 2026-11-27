import mimetypes
from io import BytesIO
from pathlib import Path

from cryptography.fernet import InvalidToken
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.files.base import ContentFile
from django.db.models import Count
from django.http import FileResponse, Http404, HttpResponseServerError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST
from django_otp.plugins.otp_totp.models import TOTPDevice

from auditlog.models import AuditEvent, record_event
from release.models import ReleasePlan

from .categories import CATEGORIES, FEATURED
from .crypto import decrypt_bytes, encrypt_bytes
from .demo import SAMPLE_ENTRIES
from .forms import (
    DesignatedPersonForm,
    VaultAttachmentForm,
    VaultEntryCreateForm,
    VaultEntryForm,
)
from .models import DesignatedPerson, VaultAttachment, VaultEntry
from .navigation import navigation
from .scanning import MalwareDetected, UploadScanError, scan_bytes


def _store_attachment(entry, upload, data):
    name = Path(upload.name).name
    content_type = (
        upload.content_type
        or mimetypes.guess_type(name)[0]
        or "application/octet-stream"
    )
    attachment = VaultAttachment(
        user=entry.user,
        entry=entry,
        original_name=name[:255],
        content_type=content_type[:100],
        size=upload.size,
    )
    attachment.file.save("upload", ContentFile(encrypt_bytes(data)), save=False)
    attachment.save()
    return attachment


def _render(request, category_key=None, add_form=None, open_dialog=False, q=""):
    nav = navigation(request.user)
    entries = VaultEntry.objects.filter(user=request.user)

    current_category = None
    category_entries = []
    if category_key:
        if category_key not in CATEGORIES:
            raise Http404("Unknown drawer")
        current_category = {"key": category_key, **CATEGORIES[category_key]}
        category_entries = list(
            entries.filter(category=category_key)
            .annotate(attachment_count=Count("attachments"))
            .order_by("-updated_at")
        )
        if q:
            needle = q.casefold()
            category_entries = [
                entry
                for entry in category_entries
                if needle in entry.name.casefold() or needle in (entry.detail or "").casefold()
            ]

    if add_form is None:
        add_form = VaultEntryCreateForm(
            initial={"category": category_key} if category_key else None
        )

    people_queryset = DesignatedPerson.objects.filter(user=request.user)
    designated_people = list(people_queryset[:2])
    designated_count = people_queryset.count()
    release_plan = ReleasePlan.objects.filter(user=request.user).first()
    mfa_enabled = TOTPDevice.objects.filter(
        user=request.user,
        confirmed=True,
    ).exists()

    setup_steps = [
        {
            "key": "record",
            "number": 1,
            "title": "Add your first record",
            "description": "Start with one drawer — a bank account, a will, or a story.",
            "done": nav["total_records"] > 0,
            "action": "add",
            "cta": "Add a record",
        },
        {
            "key": "people",
            "number": 2,
            "title": "Choose who gets access",
            "description": "Add a designated person and select the drawers they should receive.",
            "done": designated_count > 0,
            "url": reverse(
                "vault:people" if designated_count else "vault:person_add"
            ),
            "cta": "Manage people" if designated_count else "Add a person",
        },
        {
            "key": "release",
            "number": 3,
            "title": "Write the release plan",
            "description": "Leave instructions and arm the plan when you are ready.",
            "done": bool(release_plan and release_plan.armed),
            "url": reverse("release:plan"),
            "cta": "Review the plan" if release_plan and release_plan.armed else "Open release plan",
        },
        {
            "key": "security",
            "number": 4,
            "title": "Lock the vault",
            "description": "Turn on two-factor authentication for a second key.",
            "done": mfa_enabled,
            "url": reverse("accounts:security"),
            "cta": "Review security" if mfa_enabled else "Set up MFA",
        },
    ]
    setup_done = sum(1 for step in setup_steps if step["done"])

    context = {
        **nav,
        "recent": entries.order_by("-updated_at")[:4],
        "featured": [
            {
                "key": key,
                "name": CATEGORIES[key]["name"],
                "description": CATEGORIES[key]["description"],
                "count": nav["counts"].get(key, 0),
                "url": reverse("vault:category", args=[key]),
            }
            for key in FEATURED
        ],
        "current_category": current_category,
        "entries": category_entries,
        "entry_count": len(category_entries),
        "q": q,
        "add_form": add_form,
        "open_dialog": open_dialog,
        "designated_people": designated_people,
        "has_designated_people": bool(designated_people),
        "designated_count": designated_count,
        "mfa_enabled": mfa_enabled,
        "release_plan_armed": bool(release_plan and release_plan.armed),
        "setup_steps": setup_steps,
        "setup_done": setup_done,
        "setup_total": len(setup_steps),
        "setup_percent": round(setup_done / len(setup_steps) * 100),
        "setup_complete": setup_done == len(setup_steps),
        "current_section": "vault",
    }
    return render(request, "vault/vault.html", context)


@login_required
def overview(request):
    record_event(request, AuditEvent.Action.VAULT_VIEW, "Opened the vault overview")
    return _render(request)


@login_required
def category(request, category):
    if category not in CATEGORIES:
        raise Http404("Unknown drawer")
    record_event(request, AuditEvent.Action.VAULT_VIEW, f"Opened {CATEGORIES[category]['name']}")
    return _render(request, category_key=category, q=request.GET.get("q", "").strip())


@login_required
@require_POST
def add(request):
    form = VaultEntryCreateForm(request.POST, request.FILES)
    if form.is_valid():
        attachments = form.cleaned_data.get("attachments") or []
        attachment_data = []

        for upload in attachments:
            upload.seek(0)
            data = upload.read()
            try:
                scan_bytes(data)
            except MalwareDetected:
                form.add_error(
                    "attachments",
                    f"“{Path(upload.name).name}” was rejected by the malware scanner.",
                )
                return _render(
                    request,
                    category_key=form.cleaned_data.get("category"),
                    add_form=form,
                    open_dialog=True,
                )
            except UploadScanError:
                form.add_error(
                    "attachments",
                    "Upload scanning is unavailable. Try again later.",
                )
                return _render(
                    request,
                    category_key=form.cleaned_data.get("category"),
                    add_form=form,
                    open_dialog=True,
                )
            upload.seek(0)
            attachment_data.append((upload, data))

        entry = form.save(commit=False)
        entry.user = request.user
        entry.save()
        record_event(
            request,
            AuditEvent.Action.ENTRY_CREATE,
            f"Added “{entry.name}” to {entry.get_category_display()}",
            target=entry,
        )

        for upload, data in attachment_data:
            attachment = _store_attachment(entry, upload, data)
            record_event(
                request,
                AuditEvent.Action.ATTACHMENT_UPLOAD,
                f"Uploaded “{attachment.original_name}” to “{entry.name}”",
                target=attachment,
            )

        suffix = (
            f" with {len(attachment_data)} attachment"
            f"{'' if len(attachment_data) == 1 else 's'}"
            if attachment_data
            else ""
        )
        messages.success(request, f"“{entry.name}” added{suffix}.")
        return redirect("vault:category", category=entry.category)

    category_key = request.POST.get("category")
    if category_key not in CATEGORIES:
        category_key = None
    return _render(request, category_key=category_key, add_form=form, open_dialog=True)


@login_required
def edit(request, pk):
    entry = get_object_or_404(VaultEntry, pk=pk, user=request.user)

    if request.method == "POST":
        form = VaultEntryForm(request.POST, instance=entry)
        if form.is_valid():
            entry = form.save()
            record_event(
                request,
                AuditEvent.Action.ENTRY_UPDATE,
                f"Updated “{entry.name}” in {entry.get_category_display()}",
                target=entry,
            )
            messages.success(request, "Record updated.")
            return redirect("vault:category", category=entry.category)
    else:
        form = VaultEntryForm(instance=entry)

    return render(
        request,
        "vault/form.html",
        {
            **navigation(request.user),
            "entry": entry,
            "form": form,
            "attachments": entry.attachments.all(),
            "attachment_form": VaultAttachmentForm(),
            "current_section": "vault",
        },
    )


@login_required
@require_POST
def delete(request, pk):
    entry = get_object_or_404(VaultEntry, pk=pk, user=request.user)
    category_key = entry.category
    name = entry.name
    record_event(
        request,
        AuditEvent.Action.ENTRY_DELETE,
        f"Deleted “{name}” from {entry.get_category_display()}",
        target=entry,
    )
    entry.delete()
    messages.success(request, f"“{name}” deleted.")
    return redirect("vault:category", category=category_key)


@login_required
@require_POST
def seed(request):
    if VaultEntry.objects.filter(user=request.user).exists():
        messages.info(request, "This vault already has records, so the sample set was not added.")
    else:
        for category_key, name, detail in SAMPLE_ENTRIES:
            VaultEntry.objects.create(user=request.user, category=category_key, name=name, detail=detail)
        record_event(request, AuditEvent.Action.SEED, f"Loaded {len(SAMPLE_ENTRIES)} sample records")
        messages.success(request, "Sample records added. Edit or delete them at any time.")
    return redirect("vault:overview")


@login_required
@require_POST
def attachment_upload(request, pk):
    entry = get_object_or_404(VaultEntry, pk=pk, user=request.user)
    form = VaultAttachmentForm(request.POST, request.FILES)

    if form.is_valid():
        upload = form.cleaned_data["file"]
        upload.seek(0)
        data = upload.read()
        try:
            scan_bytes(data)
        except MalwareDetected:
            messages.error(request, "That file was rejected by the malware scanner.")
            return redirect("vault:edit", pk=entry.pk)
        except UploadScanError:
            messages.error(request, "Upload scanning is unavailable. Try again later.")
            return redirect("vault:edit", pk=entry.pk)

        attachment = _store_attachment(entry, upload, data)
        record_event(
            request,
            AuditEvent.Action.ATTACHMENT_UPLOAD,
            f"Uploaded “{attachment.original_name}” to “{entry.name}”",
            target=attachment,
        )
        messages.success(request, f"“{attachment.original_name}” attached.")
    else:
        messages.error(request, form.errors["file"][0])

    return redirect("vault:edit", pk=entry.pk)


@login_required
def attachment_download(request, pk):
    attachment = get_object_or_404(VaultAttachment, pk=pk, user=request.user)

    try:
        with attachment.file.open("rb") as stored:
            data = decrypt_bytes(stored.read())
    except InvalidToken:
        return HttpResponseServerError("This attachment could not be decrypted.")

    record_event(
        request,
        AuditEvent.Action.ATTACHMENT_DOWNLOAD,
        f"Downloaded “{attachment.original_name}” from “{attachment.entry.name}”",
        target=attachment,
    )

    response = FileResponse(
        BytesIO(data),
        as_attachment=True,
        filename=attachment.original_name,
        content_type=attachment.content_type,
    )
    response["Cache-Control"] = "private, no-store"
    return response


@login_required
@require_POST
def attachment_delete(request, pk):
    attachment = get_object_or_404(VaultAttachment, pk=pk, user=request.user)
    entry_id = attachment.entry_id
    name = attachment.original_name
    record_event(
        request,
        AuditEvent.Action.ATTACHMENT_DELETE,
        f"Deleted “{name}” from “{attachment.entry.name}”",
        target=attachment,
    )
    attachment.delete()
    messages.success(request, f"“{name}” removed.")
    return redirect("vault:edit", pk=entry_id)


@login_required
def people(request):
    context = {
        **navigation(request.user),
        "people": DesignatedPerson.objects.filter(user=request.user),
        "current_section": "people",
    }
    return render(request, "vault/people.html", context)


@login_required
def person_add(request):
    if request.method == "POST":
        form = DesignatedPersonForm(request.POST)
        if form.is_valid():
            person = form.save(commit=False)
            person.user = request.user
            person.save()
            record_event(
                request,
                AuditEvent.Action.PERSON_CREATE,
                f"Added designated person {person.full_name}",
                target=person,
            )
            messages.success(request, f"{person.full_name} added.")
            return redirect("vault:people")
    else:
        form = DesignatedPersonForm()

    return render(
        request,
        "vault/person_form.html",
        {
            **navigation(request.user),
            "form": form,
            "person": None,
            "current_section": "people",
        },
    )


@login_required
def person_edit(request, pk):
    person = get_object_or_404(DesignatedPerson, pk=pk, user=request.user)

    if request.method == "POST":
        form = DesignatedPersonForm(request.POST, instance=person)
        if form.is_valid():
            person = form.save()
            record_event(
                request,
                AuditEvent.Action.PERSON_UPDATE,
                f"Updated designated person {person.full_name}",
                target=person,
            )
            messages.success(request, "Designated person updated.")
            return redirect("vault:people")
    else:
        form = DesignatedPersonForm(instance=person)

    return render(
        request,
        "vault/person_form.html",
        {
            **navigation(request.user),
            "form": form,
            "person": person,
            "current_section": "people",
        },
    )


@login_required
@require_POST
def person_delete(request, pk):
    person = get_object_or_404(DesignatedPerson, pk=pk, user=request.user)
    name = person.full_name
    record_event(
        request,
        AuditEvent.Action.PERSON_DELETE,
        f"Removed designated person {name}",
        target=person,
    )
    person.delete()
    messages.success(request, f"{name} removed.")
    return redirect("vault:people")
