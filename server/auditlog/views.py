from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import render

from vault.navigation import navigation

from .models import AuditEvent


@login_required
def activity(request):
    events = AuditEvent.objects.filter(user=request.user)
    page_obj = Paginator(events, 40).get_page(request.GET.get("page"))

    context = {
        **navigation(request.user),
        "page_obj": page_obj,
        "current_section": "activity",
    }
    return render(request, "auditlog/activity.html", context)
