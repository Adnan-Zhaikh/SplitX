"""
Business logic for groups and membership management.

Views stay thin: creation, updates, soft removal, re-activation and the
"at least one active admin" invariant all live here so they are applied
consistently and inside transactions where needed.
"""

from django.core.files.storage import default_storage
from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException

from .models import Group, GroupMember


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------


class GroupAdminRequired(APIException):
    """Raised when a non-admin tries to manage a group or its members."""

    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "Only group admins can perform this action."
    default_code = "group_admin_required"


class GroupMemberNotFound(APIException):
    """Raised when the target user is not an active member of the group."""

    status_code = status.HTTP_404_NOT_FOUND
    default_detail = "Group member not found."
    default_code = "group_member_not_found"


class AlreadyGroupMember(APIException):
    """Raised when the target user is already an active member."""

    status_code = status.HTTP_409_CONFLICT
    default_detail = "This user is already a member of the group."
    default_code = "already_group_member"


class LastAdminRemoval(APIException):
    """Raised when removing a member would leave the group without an admin."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "A group must keep at least one active admin."
    default_code = "last_admin_removal"


# ---------------------------------------------------------------------------
# Membership lookups / permission helpers
# ---------------------------------------------------------------------------


def get_active_membership(group, user):
    """Return the user's active membership in ``group``, or ``None``."""
    if not (user and getattr(user, "is_authenticated", False)):
        return None
    return (
        GroupMember.objects.filter(group=group, user=user, is_active=True)
        .select_related("user")
        .first()
    )


def get_user_role(group, user):
    """Return ``"admin"``, ``"member"`` or ``None`` for the given user."""
    membership = get_active_membership(group, user)
    return membership.role if membership is not None else None


def is_group_admin(group, user) -> bool:
    """Return ``True`` when ``user`` is an active admin of ``group``."""
    return get_user_role(group, user) == GroupMember.Role.ADMIN


def require_group_admin(group, user) -> GroupMember:
    """Return the admin membership or raise ``GroupAdminRequired`` (403)."""
    membership = get_active_membership(group, user)
    if membership is None or membership.role != GroupMember.Role.ADMIN:
        raise GroupAdminRequired()
    return membership


def get_active_members(group):
    """Return the group's active memberships, using the prefetch cache if present."""
    prefetched = getattr(group, "active_members", None)
    if prefetched is not None:
        return prefetched
    return list(
        group.members.filter(is_active=True)
        .select_related("user")
        .order_by("joined_at", "id")
    )


# ---------------------------------------------------------------------------
# Group CRUD
# ---------------------------------------------------------------------------


def create_group(*, user, data):
    """Create a group and enroll the creator as its first active admin.

    Both rows are written in one transaction so a group can never exist without
    an admin membership.
    """
    picture = data.get("group_image")
    with transaction.atomic():
        group = Group.objects.create(
            name=data["name"],
            description=data.get("description") or "",
            group_type=data.get("group_type") or Group.GroupType.OTHER,
            currency=data.get("currency") or "USD",
            group_image=picture if picture else None,
            created_by=user,
        )
        GroupMember.objects.create(
            group=group,
            user=user,
            role=GroupMember.Role.ADMIN,
            is_active=True,
        )
    return group


def update_group(group, validated_data):
    """Apply validated group changes, deleting replaced/removed image files."""
    data = dict(validated_data)
    remove_image = bool(data.pop("remove_group_image", False))
    image_supplied = "group_image" in data
    new_image = data.get("group_image")
    clear_image = remove_image or (image_supplied and new_image is None)
    if remove_image:
        data.pop("group_image", None)

    old_image_name = group.group_image.name if group.group_image else None

    new_currency = data.get("currency")
    if new_currency and new_currency != group.currency:
        # Expenses and settlements are denominated in the group currency, so
        # changing it once financial records exist would corrupt balances.
        has_expenses = group.expenses.exists()
        has_settlements = group.settlements.exists()
        if has_expenses or has_settlements:
            from rest_framework.exceptions import ValidationError

            raise ValidationError(
                {
                    "currency": [
                        "The group currency cannot be changed once the group has "
                        "expenses or settlements."
                    ]
                }
            )

    for field in ("name", "description", "currency", "group_type"):
        if field in data:
            setattr(group, field, data[field] or "")
    if image_supplied and new_image is not None:
        group.group_image = new_image
    elif clear_image:
        group.group_image = None

    group.save()

    replaced = (
        image_supplied
        and new_image is not None
        and group.group_image.name != old_image_name
    )
    if old_image_name and (clear_image or replaced):
        try:
            default_storage.delete(old_image_name)
        except OSError:
            # Removing an already-missing file must not fail the update.
            pass
    return group


def delete_group(group):
    """Delete a group (cascades memberships/invitations) and its image file."""
    image_name = group.group_image.name if group.group_image else None
    group.delete()
    if image_name:
        try:
            default_storage.delete(image_name)
        except OSError:
            pass


# ---------------------------------------------------------------------------
# Member management
# ---------------------------------------------------------------------------


def add_group_member(*, group, user, role=GroupMember.Role.MEMBER):
    """Add an existing user to the group.

    If the user was removed earlier, their single membership row is reactivated
    (with the requested role and a fresh ``joined_at``) instead of creating a
    duplicate.  An already-active membership raises ``AlreadyGroupMember``.
    """
    if role not in GroupMember.Role.values:
        raise ValueError(f"Invalid role: {role!r}")

    with transaction.atomic():
        membership = (
            GroupMember.objects.select_for_update()
            .filter(group=group, user=user)
            .first()
        )
        if membership is not None and membership.is_active:
            raise AlreadyGroupMember()
        if membership is None:
            membership = GroupMember.objects.create(
                group=group,
                user=user,
                role=role,
                is_active=True,
                joined_at=timezone.now(),
            )
        else:
            membership.role = role
            membership.is_active = True
            membership.joined_at = timezone.now()
            membership.save(update_fields=["role", "is_active", "joined_at"])
    membership.user = user
    return membership


def remove_group_member(*, group, target_user_id):
    """Soft-remove an active member, keeping at least one active admin.

    The membership row is kept with ``is_active=False``.  Removing a user who is
    not an active member raises ``GroupMemberNotFound`` (404); removing the last
    remaining admin raises ``LastAdminRemoval`` (400).
    """
    try:
        target_id = int(target_user_id)
    except (TypeError, ValueError):
        raise GroupMemberNotFound() from None

    with transaction.atomic():
        membership = (
            GroupMember.objects.select_for_update()
            .select_related("user")
            .filter(group=group, user_id=target_id, is_active=True)
            .first()
        )
        if membership is None:
            raise GroupMemberNotFound()

        if membership.role == GroupMember.Role.ADMIN:
            has_other_admin = (
                GroupMember.objects.select_for_update()
                .filter(
                    group=group,
                    role=GroupMember.Role.ADMIN,
                    is_active=True,
                )
                .exclude(pk=membership.pk)
                .exists()
            )
            if not has_other_admin:
                raise LastAdminRemoval()

        membership.is_active = False
        membership.save(update_fields=["is_active"])
    return membership
