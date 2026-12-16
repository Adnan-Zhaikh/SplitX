"""
DRF object permissions for group resources.

Both permissions resolve the target group from the object itself (a ``Group``)
or from its ``.group`` attribute (a membership / invitation), then verify the
requesting user's *active* membership from the database.  Membership is checked
on every request, so removing a member revokes access immediately.
"""

from rest_framework.permissions import BasePermission

from .models import Group, GroupMember


def _resolve_group(obj):
    if isinstance(obj, Group):
        return obj
    return getattr(obj, "group", None)


class _ActiveGroupRolePermission(BasePermission):
    """Base permission requiring an active group membership (optionally a role)."""

    required_role = None
    message = "You do not have access to this group."

    def has_object_permission(self, request, view, obj):
        user = request.user
        if not (user and getattr(user, "is_authenticated", False)):
            return False
        group = _resolve_group(obj)
        if group is None:
            return False
        memberships = GroupMember.objects.filter(
            group=group, user=user, is_active=True
        )
        if self.required_role is not None:
            memberships = memberships.filter(role=self.required_role)
        return memberships.exists()


class IsGroupMember(_ActiveGroupRolePermission):
    """Allow access only to active members of the group (any role)."""

    message = "You must be an active member of this group to access it."


class IsGroupAdmin(_ActiveGroupRolePermission):
    """Allow access only to active admins of the group."""

    required_role = GroupMember.Role.ADMIN
    message = "Only group admins can perform this action."
