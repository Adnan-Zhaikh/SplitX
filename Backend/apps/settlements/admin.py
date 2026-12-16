from django.contrib import admin

from .models import Settlement


@admin.register(Settlement)
class SettlementAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "group",
        "paid_by",
        "paid_to",
        "amount",
        "currency",
        "status",
        "paid_at",
        "created_at",
    )
    list_filter = ("status", "currency", "group")
    search_fields = (
        "group__name",
        "paid_by__email",
        "paid_to__email",
        "note",
        "payment_method",
    )
    readonly_fields = ("created_at", "updated_at")
    date_hierarchy = "created_at"
