from django.contrib import admin

from .models import VaultAttachment, VaultEntry


@admin.register(VaultEntry)
class VaultEntryAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "category", "updated_at")
    list_filter = ("category",)
    search_fields = ("name", "user__email")
    readonly_fields = ("created_at", "updated_at")


@admin.register(VaultAttachment)
class VaultAttachmentAdmin(admin.ModelAdmin):
    list_display = ("original_name", "entry", "user", "size", "created_at")
    search_fields = ("original_name", "entry__name", "user__email")
    readonly_fields = ("user", "entry", "file", "original_name", "content_type", "size", "created_at")
