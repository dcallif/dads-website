from django.contrib import admin

from .models import AuditEvent


@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ("created_at", "user", "action", "summary", "ip_address")
    list_filter = ("action",)
    search_fields = ("user__email", "summary")
    readonly_fields = (
        "user",
        "action",
        "summary",
        "target_type",
        "target_id",
        "ip_address",
        "user_agent",
        "created_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
