from django.urls import path

from . import views

app_name = "vault"

urlpatterns = [
    path("vault/", views.overview, name="overview"),
    path("vault/add/", views.add, name="add"),
    path("vault/seed/", views.seed, name="seed"),
    path("vault/people/", views.people, name="people"),
    path("vault/people/add/", views.person_add, name="person_add"),
    path("vault/people/<int:pk>/edit/", views.person_edit, name="person_edit"),
    path("vault/people/<int:pk>/delete/", views.person_delete, name="person_delete"),
    path("vault/<slug:category>/", views.category, name="category"),
    path("vault/record/<int:pk>/edit/", views.edit, name="edit"),
    path("vault/record/<int:pk>/delete/", views.delete, name="delete"),
    path("vault/record/<int:pk>/attachments/upload/", views.attachment_upload, name="attachment_upload"),
    path("vault/attachment/<int:pk>/download/", views.attachment_download, name="attachment_download"),
    path("vault/attachment/<int:pk>/delete/", views.attachment_delete, name="attachment_delete"),
]
