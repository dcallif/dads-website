from django.urls import path

from . import views

app_name = "release"

urlpatterns = [
    path("vault/release/", views.plan, name="plan"),
    path("vault/release/arm/", views.arm, name="arm"),
    path("vault/release/disarm/", views.disarm, name="disarm"),
    path("release/request/", views.request_access, name="request"),
    path("release/evidence/<int:pk>/download/", views.evidence_download, name="evidence_download"),
    path("release/access/<str:token>/", views.access, name="access"),
    path(
        "release/access/<str:token>/attachment/<int:pk>/",
        views.access_attachment,
        name="access_attachment",
    ),
]
