"""Django admin configuration for groups and memberships."""

from django.contrib import admin

from .models import Group, GroupMember


class GroupMemberInline(admin.TabularInline):
    model = GroupMember
    extra = 0
    fields = ("user", "role", "is_active", "joined_at")
    readonly_fields = ("joined_at",)


@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "created_by", "currency", "created_at")
    search_fields = ("name", "description", "created_by__email")
    list_filter = ("currency", "created_at")
    readonly_fields = ("created_at", "updated_at")
    inlines = (GroupMemberInline,)


@admin.register(GroupMember)
class GroupMemberAdmin(admin.ModelAdmin):
    list_display = ("id", "group", "user", "role", "is_active", "joined_at")
    list_filter = ("role", "is_active")
    search_fields = ("group__name", "user__email", "user__full_name")
    readonly_fields = ("joined_at",)
