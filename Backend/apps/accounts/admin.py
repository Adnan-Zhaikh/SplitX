"""Django admin configuration for the custom user and settings models."""

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import AdminPasswordChangeForm, BaseUserCreationForm
from django import forms

from .models import UserSettings

User = get_user_model()


class AccountCreationForm(BaseUserCreationForm):
    """Admin add-user form bound to the custom User model."""

    class Meta:
        model = User
        fields = ("email", "username", "full_name")
        field_classes = {"username": forms.CharField}


class AccountChangeForm(forms.ModelForm):
    """Admin edit-user form bound to the custom User model."""

    class Meta:
        model = User
        fields = (
            "email",
            "username",
            "full_name",
            "phone_number",
            "profile_picture",
            "is_active",
            "is_staff",
            "is_superuser",
            "groups",
            "user_permissions",
        )


class UserSettingsInline(admin.StackedInline):
    model = UserSettings
    can_delete = False
    extra = 0
    max_num = 1
    fields = (
        "currency",
        "email_notifications",
        "push_notifications",
        "settlement_reminders",
        "language",
        "timezone",
    )


@admin.register(User)
class SplitXUserAdmin(BaseUserAdmin):
    form = AccountChangeForm
    add_form = AccountCreationForm
    change_password_form = AdminPasswordChangeForm
    inlines = (UserSettingsInline,)

    list_display = ("email", "username", "full_name", "is_active", "is_staff", "date_joined")
    list_filter = ("is_active", "is_staff", "is_superuser", "groups")
    search_fields = ("email", "username", "full_name", "phone_number")
    ordering = ("email",)
    filter_horizontal = ("groups", "user_permissions")
    readonly_fields = ("last_login", "date_joined", "created_at", "updated_at")

    fieldsets = (
        (None, {"fields": ("email", "password", "username")}),
        ("Personal info", {"fields": ("full_name", "phone_number", "profile_picture")}),
        (
            "Permissions",
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        ("Important dates", {"fields": ("last_login", "date_joined", "created_at", "updated_at")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "username",
                    "full_name",
                    "password1",
                    "password2",
                ),
            },
        ),
    )


@admin.register(UserSettings)
class UserSettingsAdmin(admin.ModelAdmin):
    list_display = ("user", "currency", "language", "timezone", "email_notifications", "push_notifications")
    search_fields = ("user__email", "user__full_name")
    list_filter = ("currency", "language", "email_notifications", "push_notifications")
