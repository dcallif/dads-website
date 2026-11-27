import logging
import mimetypes
from io import BytesIO
from pathlib import Path

from cryptography.fernet import InvalidToken
from django.conf import settings
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.core import signing
from django.core.files.base import ContentFile
from django.core.mail import send_mail
from django.db.models import Count
from django.http import FileResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.throttle import THROTTLE_MESSAGE, is_rate_limited
from auditlog.models import AuditEvent, record_event
from vault.crypto import decrypt_bytes, encrypt_bytes
from vault.models import VaultAttachment, VaultEntry
from vault.navigation import navigation
from vault.scanning import MalwareDetected, UploadScanError, scan_bytes

from .forms import ReleasePlanForm, ReleaseRequestForm
from .models import ReleaseEvidence, ReleasePlan, ReleaseRequest
from .tokens import read_access_token

logger = logging.getLogger(__name__)


def _get_plan(user):
    plan, _ = ReleasePlan.objects.get_or_create(user=user)
    return plan


def _store_evidence(release_request, upload, data):
    name = Path(upload.name).name
    content_type = (
        upload.content_type
        or mimetypes.guess_type(name)[0]
        or "application/octet-stream"
    )
    evidence = ReleaseEvidence(
        release_request=release_request,
        original_name=name[:255],
        content_type=content_type[:100],
        size=upload.size,
    )
    evidence.file.save("evidence", ContentFile(encrypt_bytes(data)), save=False)
    evidence.save()
    return evidence


def _notify_reviewer(request, release_request):
    email = getattr(settings, "RELEASE_REVIEW_EMAIL", "")
    if not email:
        return

    admin_url = request.build_absolute_uri(
        reverse("admin:release_releaserequest_change", args=[release_request.pk])
    )
    send_mail(
        "Vault release request awaiting review",
        (
            f"{release_request.designated_person.full_name} requested release access "
            f"for {release_request.plan.user.email}.\n\n"
            f"Supporting documents: {release_request.evidence.count()}\n\n"
            f"Review it here: {admin_url}\n"
        ),
        settings.DEFAULT_FROM_EMAIL,
        [email],
        fail_silently=True,
    )


def _load_access(token):
    try:
        payload = read_access_token(token, settings.RELEASE_ACCESS_DAYS * 86400)
    except (signing.BadSignature, signing.SignatureExpired):
        return None

    release_request = (
        ReleaseRequest.objects.select_related("plan__user", "designated_person")
        .filter(pk=payload.get("request"), status=ReleaseRequest.Status.APPROVED)
        .first()
    )
    if release_request is None:
        return None
    if not release_request.plan.armed or release_request.designated_person is None:
        return None
    if str(release_request.designated_person_id) != str(payload.get("person")):
        return None
    if release_request.requester_email.lower() != str(payload.get("email", "")).lower():
        return None
    if (
        release_request.access_expires_at is not None
        and timezone.now() > release_request.access_expires_at
    ):
        return None

    return release_request


@login_required
def plan(request):
    release_plan = _get_plan(request.user)

    if request.method == "POST":
        form = ReleasePlanForm(request.POST, instance=release_plan)
        if form.is_valid():
            form.save()
            messages.success(request, "Release plan saved.")
            return redirect("release:plan")
    else:
        form = ReleasePlanForm(instance=release_plan)

    people = request.user.designated_people.all()
    requests = release_plan.requests.select_related("designated_person").filter(
        status__in=[ReleaseRequest.Status.PENDING, ReleaseRequest.Status.APPROVED]
    )

    context = {
        **navigation(request.user),
        "current_section": "release",
        "plan": release_plan,
        "form": form,
        "people": people,
        "requests": requests,
        "can_arm": any(person.categories for person in people),
    }
    return render(request, "release/plan.html", context)


@login_required
@require_POST
def arm(request):
    release_plan = _get_plan(request.user)
    people = list(request.user.designated_people.all())

    if not any(person.categories for person in people):
        messages.error(
            request,
            "Add at least one designated person with drawers selected before arming the plan.",
        )
        return redirect("release:plan")

    release_plan.armed = True
    release_plan.armed_at = timezone.now()
    release_plan.save(update_fields=["armed", "armed_at", "updated_at"])
    record_event(request, AuditEvent.Action.RELEASE_ARMED, "Armed the release plan")
    messages.success(request, "Release plan armed. Requests will require manual review.")
    return redirect("release:plan")


@login_required
@require_POST
def disarm(request):
    release_plan = _get_plan(request.user)
    release_plan.armed = False
    release_plan.armed_at = None
    release_plan.save(update_fields=["armed", "armed_at", "updated_at"])

    cancelled = release_plan.requests.filter(
        status__in=[ReleaseRequest.Status.PENDING, ReleaseRequest.Status.APPROVED]
    ).update(status=ReleaseRequest.Status.CANCELLED)

    record_event(
        request,
        AuditEvent.Action.RELEASE_DISARMED,
        f"Disarmed the release plan and cancelled {cancelled} request(s)",
    )
    messages.success(request, "Release plan disarmed. Pending access was cancelled.")
    return redirect("release:plan")


def request_access(request):
    if request.method == "POST":
        if is_rate_limited(request, "release_request", 5, 3600):
            form = ReleaseRequestForm(request.POST, request.FILES)
            form.add_error(None, THROTTLE_MESSAGE)
            return render(request, "release/request.html", {"form": form})

        form = ReleaseRequestForm(request.POST, request.FILES)
        if form.is_valid():
            owner_email = form.cleaned_data["owner_email"]
            requester_email = form.cleaned_data["requester_email"]
            release_plan = (
                ReleasePlan.objects.select_related("user")
                .filter(armed=True, user__email__iexact=owner_email)
                .first()
            )
            person = None
            if release_plan is not None:
                person = release_plan.user.designated_people.filter(
                    email__iexact=requester_email
                ).first()

            if release_plan is not None and person is not None and person.categories:
                already_pending = ReleaseRequest.objects.filter(
                    plan=release_plan,
                    designated_person=person,
                    status=ReleaseRequest.Status.PENDING,
                ).exists()
                if not already_pending:
                    evidence = form.cleaned_data.get("evidence")
                    evidence_data = None
                    if evidence:
                        evidence.seek(0)
                        evidence_data = evidence.read()
                        try:
                            scan_bytes(evidence_data)
                        except MalwareDetected:
                            form.add_error(
                                "evidence",
                                "That file was rejected by the malware scanner.",
                            )
                            return render(request, "release/request.html", {"form": form})
                        except UploadScanError:
                            form.add_error(
                                None,
                                "Upload scanning is unavailable. Try again later.",
                            )
                            return render(request, "release/request.html", {"form": form})

                    release_request = ReleaseRequest.objects.create(
                        plan=release_plan,
                        designated_person=person,
                        requester_email=requester_email,
                        message=form.cleaned_data["message"],
                    )
                    record_event(
                        request,
                        AuditEvent.Action.RELEASE_REQUESTED,
                        f"Release requested by {person.full_name}",
                        user=release_plan.user,
                        target=release_request,
                    )
                    if evidence and evidence_data is not None:
                        stored = _store_evidence(release_request, evidence, evidence_data)
                        record_event(
                            request,
                            AuditEvent.Action.RELEASE_EVIDENCE_UPLOADED,
                            f"Supporting document uploaded: {stored.original_name}",
                            user=release_plan.user,
                            target=release_request,
                        )
                    try:
                        _notify_reviewer(request, release_request)
                    except Exception:
                        logger.exception("Could not notify release reviewer")

            return render(request, "release/request_done.html")
    else:
        form = ReleaseRequestForm()

    return render(request, "release/request.html", {"form": form})


def access(request, token):
    release_request = _load_access(token)
    if release_request is None:
        return render(request, "release/access_error.html", status=404)

    person = release_request.designated_person
    entries = (
        VaultEntry.objects.filter(
            user=release_request.plan.user,
            category__in=person.categories,
        )
        .annotate(attachment_count=Count("attachments"))
        .order_by("category", "-updated_at")
    )

    record_event(
        request,
        AuditEvent.Action.RELEASE_ACCESSED,
        f"Release access opened by {person.full_name}",
        user=release_request.plan.user,
        target=release_request,
    )

    response = render(
        request,
        "release/access.html",
        {
            "release_request": release_request,
            "person": person,
            "entries": entries,
            "token": token,
        },
    )
    response["Cache-Control"] = "no-store"
    response["Referrer-Policy"] = "no-referrer"
    return response


@staff_member_required
def evidence_download(request, pk):
    evidence = get_object_or_404(ReleaseEvidence, pk=pk)

    try:
        with evidence.file.open("rb") as stored:
            data = decrypt_bytes(stored.read())
    except InvalidToken:
        return render(request, "release/access_error.html", status=404)

    record_event(
        request,
        AuditEvent.Action.RELEASE_EVIDENCE_DOWNLOADED,
        f"Release evidence downloaded: {evidence.original_name}",
        target=evidence,
    )

    response = FileResponse(
        BytesIO(data),
        as_attachment=True,
        filename=evidence.original_name,
        content_type=evidence.content_type,
    )
    response["Cache-Control"] = "no-store"
    response["Referrer-Policy"] = "no-referrer"
    return response


def access_attachment(request, token, pk):
    release_request = _load_access(token)
    if release_request is None:
        return render(request, "release/access_error.html", status=404)

    person = release_request.designated_person
    attachment = get_object_or_404(
        VaultAttachment,
        pk=pk,
        entry__user=release_request.plan.user,
        entry__category__in=person.categories,
    )

    try:
        with attachment.file.open("rb") as stored:
            data = decrypt_bytes(stored.read())
    except InvalidToken:
        return render(request, "release/access_error.html", status=404)

    record_event(
        request,
        AuditEvent.Action.RELEASE_ATTACHMENT_DOWNLOADED,
        f"Release attachment {attachment.original_name} downloaded by {person.full_name}",
        user=release_request.plan.user,
        target=attachment,
    )

    response = FileResponse(
        BytesIO(data),
        as_attachment=True,
        filename=attachment.original_name,
        content_type=attachment.content_type,
    )
    response["Cache-Control"] = "no-store"
    response["Referrer-Policy"] = "no-referrer"
    return response
