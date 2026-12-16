"""Django admin configuration for expenses and splits."""

from django.contrib import admin

from .models import Expense, ExpenseSplit


class ExpenseSplitInline(admin.TabularInline):
    model = ExpenseSplit
    extra = 0
    fields = ("user", "share_amount", "split_type", "percentage", "created_at")
    readonly_fields = ("created_at",)


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "title",
        "group",
        "amount",
        "currency",
        "paid_by",
        "expense_date",
        "split_type",
    )
    list_filter = ("currency", "category", "expense_date")
    search_fields = ("title", "description", "group__name", "paid_by__email")
    date_hierarchy = "expense_date"
    readonly_fields = ("created_at", "updated_at", "split_type")
    inlines = (ExpenseSplitInline,)


@admin.register(ExpenseSplit)
class ExpenseSplitAdmin(admin.ModelAdmin):
    list_display = ("id", "expense", "user", "share_amount", "split_type", "percentage")
    list_filter = ("split_type",)
    search_fields = ("expense__title", "user__email", "user__full_name")
    readonly_fields = ("created_at",)
