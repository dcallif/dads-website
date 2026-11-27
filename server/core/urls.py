from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.index, name="index"),
    path("about/", views.about, name="about"),
    path("contact/", views.contact, name="contact"),
    path("privacy/", views.privacy, name="privacy"),
    path("terms/", views.terms, name="terms"),
    path("robots.txt", views.robots, name="robots"),
    path("health", views.healthz, name="health"),
    path("health/", views.healthz, name="health_slash"),
    path("healthz", views.healthz, name="healthz"),
    path("healthz/", views.healthz, name="healthz_slash"),
    path("readyz", views.readyz, name="readyz"),
    path("readyz/", views.readyz, name="readyz_slash"),
]
