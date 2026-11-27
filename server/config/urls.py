from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("accounts.urls")),
    path("", include("auditlog.urls")),
    path("", include("release.urls")),
    path("", include("vault.urls")),
    path("", include("core.urls")),
    # Keep the concept's original .html links working during the rebuild.
    path("index.html", RedirectView.as_view(pattern_name="core:index", permanent=False)),
    path("about.html", RedirectView.as_view(pattern_name="core:about", permanent=False)),
    path("contact.html", RedirectView.as_view(pattern_name="core:contact", permanent=False)),
    path("login.html", RedirectView.as_view(pattern_name="accounts:login", permanent=False)),
    path("register.html", RedirectView.as_view(pattern_name="accounts:register", permanent=False)),
    path("vault.html", RedirectView.as_view(pattern_name="vault:overview", permanent=False)),
    path("privacy.html", RedirectView.as_view(pattern_name="core:privacy", permanent=False)),
    path("terms.html", RedirectView.as_view(pattern_name="core:terms", permanent=False)),
]
