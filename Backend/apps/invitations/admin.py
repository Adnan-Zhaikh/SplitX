"""Django admin configuration for invitations."""

from django.contrib import admin

from .models import Invitation


@admin.register(Invitation)
class InvitationAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "group",
        "invitation_type",
        "status",
        "email",
        "invited_by",
        "expires_at",
        "created_at",
    )
    list_filter = ("invitation_type", "status", "created_at")
    search_fields = ("group__name", "email", "invited_by__email", "token")
    readonly_fields = ("token", "created_at")
    autocomplete_fields = ("group", "invited_by")
