from django.urls import path

from . import views

app_name = "auditlog"

urlpatterns = [
    path("vault/activity/", views.activity, name="activity"),
]
