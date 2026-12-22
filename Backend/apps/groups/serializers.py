"""
Serializers for groups and membership management.

* ``GroupWriteSerializer`` validates create/PATCH payloads (including optional
  multipart group image uploads and camelCase aliases).
* ``GroupSerializer`` shapes read responses with canonical snake_case fields
  plus camelCase mirrors used by the frontend.
* ``GroupMemberSerializer`` / ``GroupMemberCreateSerializer`` cover member
  listing and adding existing users by id or email.
"""

from django.contrib.auth import get_user_model
from rest_framework import serializers

from apps.accounts.models import UserSettings
from apps.accounts.serializers import AliasInputMixin

from . import services
from .models import Group, GroupMember

User = get_user_model()

MAX_GROUP_IMAGE_SIZE = 5 * 1024 * 1024  # 5 MB
ALLOWED_GROUP_IMAGE_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
    "image/gif",
}


# ---------------------------------------------------------------------------
# URL helpers (shared with the invitations serializers)
# ---------------------------------------------------------------------------


def avatar_url_for_user(user, request):
    """Picture URL, else ``preset:<id>`` for an illustrated avatar, else ``None``."""
    if user is None:
        return None
    if not getattr(user, "profile_picture", None):
        preset = getattr(user, "avatar_preset", "")
        return f"preset:{preset}" if preset else None
    try:
        url = user.profile_picture.url
    except ValueError:
        return None
    return request.build_absolute_uri(url) if request is not None else url


def image_url_for_group(group, request):
    """Absolute URL of a group's image, or ``None``."""
    if group is None or not getattr(group, "group_image", None):
        return None
    try:
        url = group.group_image.url
    except ValueError:
        return None
    return request.build_absolute_uri(url) if request is not None else url


# ---------------------------------------------------------------------------
# Users / members
# ---------------------------------------------------------------------------


class MemberUserSerializer(serializers.ModelSerializer):
    """Compact user summary embedded in group, creator and member responses."""

    name = serializers.CharField(source="full_name", read_only=True)
    phone = serializers.CharField(source="phone_number", read_only=True)
    avatar_url = serializers.SerializerMethodField()
    avatarUrl = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id",
            "username",
            "full_name",
            "name",
            "email",
            "phone_number",
            "phone",
            "avatar_url",
            "avatarUrl",
        )
        read_only_fields = fields

    def get_avatar_url(self, obj):
        return avatar_url_for_user(obj, self.context.get("request"))

    def get_avatarUrl(self, obj):
        return self.get_avatar_url(obj)


class GroupMemberSerializer(serializers.ModelSerializer):
    """Read representation of a group membership (active or inactive)."""

    group = serializers.IntegerField(source="group_id", read_only=True)
    user = MemberUserSerializer(read_only=True)
    user_id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(source="user.full_name", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    avatar_url = serializers.SerializerMethodField()
    avatarUrl = serializers.SerializerMethodField()
    joinedAt = serializers.DateTimeField(source="joined_at", read_only=True)

    class Meta:
        model = GroupMember
        fields = (
            "id",
            "group",
            "user",
            "user_id",
            "name",
            "email",
            "avatar_url",
            "avatarUrl",
            "role",
            "joined_at",
            "joinedAt",
            "is_active",
        )
        read_only_fields = fields

    def get_avatar_url(self, obj):
        return avatar_url_for_user(obj.user, self.context.get("request"))

    def get_avatarUrl(self, obj):
        return self.get_avatar_url(obj)


class GroupMemberCreateSerializer(AliasInputMixin, serializers.Serializer):
    """Validate adding an existing user to a group by ``user_id`` or ``email``."""

    input_aliases = {
        "userId": "user_id",
        "user": "user_id",
        "memberEmail": "email",
    }

    user_id = serializers.IntegerField(required=False, min_value=1)
    email = serializers.EmailField(required=False)
    role = serializers.ChoiceField(
        choices=GroupMember.Role.choices,
        required=False,
        default=GroupMember.Role.MEMBER,
    )

    def prepare_aliased_data(self, data):
        email = data.get("email")
        if isinstance(email, str):
            data["email"] = email.strip().lower()
        role = data.get("role")
        if isinstance(role, str):
            data["role"] = role.strip().lower()
        return data

    def validate(self, attrs):
        attrs = super().validate(attrs)
        user_id = attrs.get("user_id")
        email = attrs.get("email")

        if user_id is None and not email:
            raise serializers.ValidationError(
                {"user_id": ["Provide either 'user_id' or 'email'."]}
            )

        user = None
        if user_id is not None:
            user = User.objects.filter(pk=user_id).first()
            if user is None:
                raise serializers.ValidationError(
                    {"user_id": ["No user found with this ID."]}
                )

        if email:
            email_user = User.objects.filter(email__iexact=email).first()
            if email_user is None:
                raise serializers.ValidationError(
                    {"email": ["No registered user with this email."]}
                )
            if user is None:
                user = email_user
            elif email_user.pk != user.pk:
                raise serializers.ValidationError(
                    {"email": ["This email does not match the user_id provided."]}
                )

        attrs["user"] = user
        attrs["role"] = attrs.get("role") or GroupMember.Role.MEMBER
        return attrs


# ---------------------------------------------------------------------------
# Groups
# ---------------------------------------------------------------------------


class GroupWriteSerializer(AliasInputMixin, serializers.ModelSerializer):
    """Validate group creation and partial updates (JSON or multipart)."""

    input_aliases = {
        "groupImage": "group_image",
        "image": "group_image",
        "type": "group_type",
        "groupType": "group_type",
        "removeGroupImage": "remove_group_image",
        "remove_image": "remove_group_image",
    }

    name = serializers.CharField(max_length=120, required=True)
    description = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=2000,
        default="",
    )
    currency = serializers.ChoiceField(
        choices=UserSettings.Currency.choices,
        required=False,
        default=UserSettings.Currency.USD,
    )
    group_type = serializers.ChoiceField(
        choices=Group.GroupType.choices,
        required=False,
        default=Group.GroupType.OTHER,
    )
    group_image = serializers.ImageField(required=False, allow_null=True)
    remove_group_image = serializers.BooleanField(
        write_only=True,
        required=False,
        default=False,
    )

    class Meta:
        model = Group
        fields = (
            "name",
            "description",
            "currency",
            "group_type",
            "group_image",
            "remove_group_image",
        )

    def prepare_aliased_data(self, data):
        currency = data.get("currency")
        if isinstance(currency, str):
            data["currency"] = currency.strip().upper()
        group_type = data.get("group_type")
        if isinstance(group_type, str):
            data["group_type"] = group_type.strip().lower()
        return data

    def validate_name(self, value):
        value = value.strip()
        if len(value) < 2:
            raise serializers.ValidationError(
                "Group name must be at least 2 characters long."
            )
        return value

    def validate_group_image(self, value):
        if value is None:
            return None
        if getattr(value, "size", 0) > MAX_GROUP_IMAGE_SIZE:
            raise serializers.ValidationError("Group image must be 5 MB or smaller.")
        content_type = getattr(value, "content_type", "")
        if content_type and content_type.lower() not in ALLOWED_GROUP_IMAGE_TYPES:
            raise serializers.ValidationError(
                "Unsupported image type. Use JPEG, PNG, WEBP or GIF."
            )
        return value

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if (
            attrs.get("remove_group_image")
            and attrs.get("group_image") is not None
        ):
            raise serializers.ValidationError(
                {
                    "remove_group_image": [
                        "Cannot upload and remove a group image in the same request."
                    ]
                }
            )
        return attrs


class GroupSerializer(serializers.ModelSerializer):
    """Read representation of a group, including active members and caller role."""

    group_image = serializers.ImageField(read_only=True)
    groupImage = serializers.ImageField(source="group_image", read_only=True)
    image_url = serializers.SerializerMethodField()
    imageUrl = serializers.SerializerMethodField()
    type = serializers.CharField(source="group_type", read_only=True)
    created_by = serializers.PrimaryKeyRelatedField(read_only=True)
    createdBy = serializers.PrimaryKeyRelatedField(source="created_by", read_only=True)
    creator = MemberUserSerializer(source="created_by", read_only=True)
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)
    role = serializers.SerializerMethodField()
    is_admin = serializers.SerializerMethodField()
    member_count = serializers.SerializerMethodField()
    members = serializers.SerializerMethodField()

    class Meta:
        model = Group
        fields = (
            "id",
            "name",
            "description",
            "group_image",
            "groupImage",
            "image_url",
            "imageUrl",
            "currency",
            "group_type",
            "type",
            "created_by",
            "createdBy",
            "creator",
            "created_at",
            "createdAt",
            "updated_at",
            "updatedAt",
            "role",
            "is_admin",
            "member_count",
            "members",
        )
        read_only_fields = fields

    def _active_members(self, obj):
        return services.get_active_members(obj)

    def _requesting_membership(self, obj):
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if not (user and getattr(user, "is_authenticated", False)):
            return None
        for membership in self._active_members(obj):
            if membership.user_id == user.id:
                return membership
        return None

    def get_image_url(self, obj):
        return image_url_for_group(obj, self.context.get("request"))

    def get_imageUrl(self, obj):
        return self.get_image_url(obj)

    def get_role(self, obj):
        membership = self._requesting_membership(obj)
        return membership.role if membership is not None else None

    def get_is_admin(self, obj):
        return self.get_role(obj) == GroupMember.Role.ADMIN

    def get_member_count(self, obj):
        return len(self._active_members(obj))

    def get_members(self, obj):
        serializer = GroupMemberSerializer(
            self._active_members(obj),
            many=True,
            context=self.context,
        )
        return serializer.data
