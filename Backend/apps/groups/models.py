"""
Groups models: a ``Group`` shared by several people and the ``GroupMember``
through-table that links users to groups with a role.

Design notes
------------
* ``GroupMember`` has a database-level unique constraint on ``(group, user)``
  so duplicate memberships are impossible even under race conditions.
* Removing a member sets ``is_active=False`` instead of deleting the row.  This
  keeps history, lets a removed user be re-added (reactivated) without ever
  creating a duplicate row, and makes "active membership" the single source of
  truth for access checks.
* Role/status values are also enforced with ``CheckConstraint``s so raw SQL or
  admin edits cannot store invalid values.
"""

from django.conf import settings
from django.db import models
from django.db.models import Prefetch
from django.utils import timezone

from apps.accounts.models import UserSettings


class GroupQuerySet(models.QuerySet):
    """Custom queryset for groups."""

    def with_active_members(self):
        """Prefetch active memberships (with their users) into ``active_members``.

        Serializers read ``group.active_members`` to avoid N+1 queries on list
        and detail endpoints.
        """
        return self.prefetch_related(
            Prefetch(
                "members",
                queryset=GroupMember.objects.filter(is_active=True)
                .select_related("user")
                .order_by("joined_at", "id"),
                to_attr="active_members",
            )
        )


class Group(models.Model):
    """A shared expense group.  The creator automatically becomes an admin."""

    class GroupType(models.TextChoices):
        TRIP = "trip", "Trip"
        HOME = "home", "Home"
        FRIENDS = "friends", "Friends"
        WORK = "work", "Work"
        OTHER = "other", "Other"

    name = models.CharField(max_length=120)
    description = models.TextField(blank=True, default="")
    group_type = models.CharField(
        max_length=10,
        choices=GroupType.choices,
        default=GroupType.OTHER,
    )
    group_image = models.ImageField(
        upload_to="group_images/",
        blank=True,
        null=True,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="created_groups",
    )
    currency = models.CharField(
        max_length=3,
        choices=UserSettings.Currency.choices,
        default=UserSettings.Currency.USD,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = GroupQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(
                fields=["created_by", "-created_at"],
                name="group_creator_created_idx",
            ),
        ]

    def __str__(self) -> str:
        return self.name


class GroupMember(models.Model):
    """Membership of a user in a group, with a role and active flag."""

    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        MEMBER = "member", "Member"

    group = models.ForeignKey(
        Group,
        on_delete=models.CASCADE,
        related_name="members",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="group_memberships",
    )
    role = models.CharField(
        max_length=10,
        choices=Role.choices,
        default=Role.MEMBER,
    )
    joined_at = models.DateTimeField(default=timezone.now)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["joined_at", "id"]
        constraints = [
            # One membership row per (group, user) -- prevents duplicates.
            models.UniqueConstraint(
                fields=["group", "user"],
                name="unique_group_membership",
            ),
            models.CheckConstraint(
                condition=models.Q(role__in=["admin", "member"]),
                name="group_member_role_valid",
            ),
        ]
        indexes = [
            models.Index(
                fields=["user", "is_active"],
                name="group_member_user_active_idx",
            ),
            models.Index(
                fields=["group", "is_active"],
                name="group_member_group_active_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.user} in {self.group} ({self.role})"
