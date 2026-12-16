"""Django admin configuration for receipts."""

from django.contrib import admin

from .models import Receipt


@admin.register(Receipt)
class ReceiptAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "group",
        "uploaded_by",
        "merchant_name",
        "extracted_total",
        "ocr_status",
        "is_confirmed",
        "created_at",
    )
    list_filter = ("ocr_status", "is_confirmed", "created_at")
    search_fields = ("merchant_name", "group__name", "uploaded_by__email", "raw_text")
    readonly_fields = ("raw_text", "ocr_error", "created_at", "updated_at", "confirmed_at")
