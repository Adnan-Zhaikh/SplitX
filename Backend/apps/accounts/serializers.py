"""
Serializers for the accounts app.

They validate all input (registration, login, profile updates, password change
and settings) and shape the JSON returned to the Next.js frontend.  Both the
canonical snake_case field names and the camelCase aliases used by the frontend
types are accepted/produced where they differ.
"""

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from . import services
from .models import PHONE_VALIDATOR, UserSettings, validate_timezone_name

User = get_user_model()

MAX_PROFILE_PICTURE_SIZE = 5 * 1024 * 1024  # 5 MB
ALLOWED_PROFILE_PICTURE_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
    "image/gif",
}


def _mutable_input(data):
    """Return a mutable copy of dict / QueryDict input, or None for other types."""
    if hasattr(data, "dict") and callable(data.dict):
        # QueryDict (form / multipart).  ``.dict()`` returns a plain dict and
        # keeps uploaded file objects intact (unlike QueryDict.copy(), which
        # deep-copies and cannot copy open temporary files).
        return data.dict()
    if isinstance(data, dict):
        return data.copy()
    return None


class AliasInputMixin:
    """Accept alias keys (e.g. ``name`` for ``full_name``) on input."""

    input_aliases: dict[str, str] = {}

    def prepare_aliased_data(self, data):
        """Hook for subclasses to normalise/check the aliased input dict."""
        return data

    def to_internal_value(self, data):
        mutable = _mutable_input(data)
        if mutable is not None:
            for alias, canonical in self.input_aliases.items():
                if alias in mutable:
                    value = mutable.pop(alias)
                    if canonical not in mutable or mutable.get(canonical) in (None, ""):
                        mutable[canonical] = value
            data = self.prepare_aliased_data(mutable)
        return super().to_internal_value(data)


class UserSerializer(serializers.ModelSerializer):
    """Read-only representation of a user.

    Includes the canonical backend fields plus the frontend aliases
    (``name``, ``phone``, ``avatarUrl``, ``joinedAt``).
    """

    name = serializers.CharField(source="full_name", read_only=True)
    phone = serializers.CharField(source="phone_number", read_only=True)
    joinedAt = serializers.DateTimeField(source="date_joined", read_only=True)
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
            "profile_picture",
            "avatar_url",
            "avatarUrl",
            "is_active",
            "date_joined",
            "joinedAt",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_avatar_url(self, obj):
        if not obj.profile_picture:
            return f"preset:{obj.avatar_preset}" if obj.avatar_preset else None
        try:
            url = obj.profile_picture.url
        except ValueError:
            return None
        request = self.context.get("request")
        return request.build_absolute_uri(url) if request is not None else url

    def get_avatarUrl(self, obj):
        return self.get_avatar_url(obj)


class RegisterSerializer(AliasInputMixin, serializers.Serializer):
    """Validate and create a new account.

    Frontend payload: ``{ "name", "email", "password" }``.
    Optional: ``username``, ``phone_number``, ``password_confirm``.
    """

    input_aliases = {
        "full_name": "name",
        "confirm_password": "password_confirm",
        "password2": "password_confirm",
    }

    name = serializers.CharField(max_length=255, required=True, allow_blank=False)
    username = serializers.CharField(
        max_length=150,
        required=False,
        allow_blank=False,
        validators=[UnicodeUsernameValidator()],
    )
    email = serializers.EmailField(max_length=254)
    phone_number = serializers.CharField(
        max_length=32,
        required=False,
        allow_blank=True,
        validators=[PHONE_VALIDATOR],
    )
    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        style={"input_type": "password"},
    )
    password_confirm = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
        trim_whitespace=False,
        style={"input_type": "password"},
    )

    def validate(self, attrs):
        attrs = super().validate(attrs)

        name = attrs["name"].strip()
        if not name:
            raise serializers.ValidationError({"name": ["This field may not be blank."]})

        email = attrs["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError(
                {"email": ["A user with this email already exists."]}
            )

        username = attrs.get("username")
        if username:
            username = username.strip()
            if User.objects.filter(username__iexact=username).exists():
                raise serializers.ValidationError(
                    {"username": ["A user with that username already exists."]}
                )
            attrs["username"] = username
        else:
            attrs.pop("username", None)

        password = attrs["password"]
        candidate = User(email=email, full_name=name, username=username or "")
        try:
            validate_password(password, user=candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)}) from None

        confirm = attrs.get("password_confirm")
        if confirm is not None and confirm != password:
            raise serializers.ValidationError(
                {"password_confirm": ["Passwords do not match."]}
            )

        attrs["full_name"] = name
        attrs["email"] = email
        attrs.pop("name", None)
        attrs.pop("password_confirm", None)
        return attrs

    def create(self, validated_data):
        return services.register_user(
            email=validated_data["email"],
            password=validated_data["password"],
            full_name=validated_data["full_name"],
            username=validated_data.get("username"),
            phone_number=validated_data.get("phone_number", ""),
        )


class LoginSerializer(serializers.Serializer):
    """Validate the shape of login credentials (authentication happens in the view)."""

    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        style={"input_type": "password"},
    )

    def validate_email(self, value):
        return value.strip().lower()


class LogoutSerializer(AliasInputMixin, serializers.Serializer):
    """Optional refresh token for non-browser clients (cookie is used otherwise)."""

    input_aliases = {"refresh_token": "refresh"}

    refresh = serializers.CharField(required=False, allow_blank=True, trim_whitespace=True)


class DeleteAccountSerializer(serializers.Serializer):
    """Password confirmation required before an account is deleted."""

    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        style={"input_type": "password"},
    )

    def validate_password(self, value):
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if user is None or not user.check_password(value):
            raise serializers.ValidationError("Password is incorrect.")
        return value


class ProfileUpdateSerializer(AliasInputMixin, serializers.ModelSerializer):
    """Validate partial profile updates (JSON or multipart for the picture)."""

    input_aliases = {
        "name": "full_name",
        "fullName": "full_name",
        "phone": "phone_number",
        "phoneNumber": "phone_number",
        "avatar": "profile_picture",
        "profilePicture": "profile_picture",
    }

    full_name = serializers.CharField(max_length=255, required=False, allow_blank=False)
    email = serializers.EmailField(max_length=254, required=False)
    phone_number = serializers.CharField(
        max_length=32,
        required=False,
        allow_blank=True,
        validators=[PHONE_VALIDATOR],
    )
    profile_picture = serializers.ImageField(required=False, allow_null=True)
    remove_profile_picture = serializers.BooleanField(write_only=True, required=False)
    avatar_preset = serializers.RegexField(r"^[a-z]*$", max_length=32, required=False, allow_blank=True)

    class Meta:
        model = User
        fields = (
            "full_name",
            "email",
            "phone_number",
            "profile_picture",
            "remove_profile_picture",
            "avatar_preset",
        )

    def validate_full_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("This field may not be blank.")
        return value

    def validate_email(self, value):
        email = value.strip().lower()
        queryset = User.objects.filter(email__iexact=email)
        if self.instance is not None:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return email

    def validate_profile_picture(self, value):
        if value is None:
            return None
        if getattr(value, "size", 0) > MAX_PROFILE_PICTURE_SIZE:
            raise serializers.ValidationError("Profile picture must be 5 MB or smaller.")
        content_type = getattr(value, "content_type", "")
        if content_type and content_type.lower() not in ALLOWED_PROFILE_PICTURE_TYPES:
            raise serializers.ValidationError(
                "Unsupported image type. Use JPEG, PNG, WEBP or GIF."
            )
        return value

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if (
            attrs.get("remove_profile_picture")
            and attrs.get("profile_picture") is not None
        ):
            raise serializers.ValidationError(
                {
                    "remove_profile_picture": [
                        "Cannot upload and remove a profile picture in the same request."
                    ]
                }
            )
        return attrs


class ChangePasswordSerializer(AliasInputMixin, serializers.Serializer):
    """Validate current/new passwords before the service updates them."""

    input_aliases = {
        "old_password": "current_password",
        "currentPassword": "current_password",
        "newPassword": "new_password",
        "confirm_password": "new_password_confirm",
        "password_confirm": "new_password_confirm",
    }

    current_password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        style={"input_type": "password"},
    )
    new_password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        style={"input_type": "password"},
    )
    new_password_confirm = serializers.CharField(
        write_only=True,
        required=False,
        trim_whitespace=False,
        style={"input_type": "password"},
    )

    def _get_user(self):
        request = self.context.get("request")
        return self.context.get("user") or getattr(request, "user", None)

    def validate_current_password(self, value):
        user = self._get_user()
        if user is None or not user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def validate(self, attrs):
        attrs = super().validate(attrs)
        user = self._get_user()
        new_password = attrs["new_password"]

        if new_password == attrs["current_password"]:
            raise serializers.ValidationError(
                {"new_password": ["New password must be different from the current password."]}
            )

        confirm = attrs.get("new_password_confirm")
        if confirm is not None and confirm != new_password:
            raise serializers.ValidationError(
                {"new_password_confirm": ["Passwords do not match."]}
            )

        try:
            validate_password(new_password, user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"new_password": list(exc.messages)}) from None

        attrs.pop("new_password_confirm", None)
        return attrs


class UserSettingsSerializer(AliasInputMixin, serializers.ModelSerializer):
    """Currency, notification, language and timezone preferences."""

    input_aliases = {
        "emailNotifications": "email_notifications",
        "pushNotifications": "push_notifications",
        "settlementReminders": "settlement_reminders",
        "profileVisibleToGroupMembers": "profile_visible_to_group_members",
        "twoFactorEnabled": "two_factor_enabled",
    }

    currency = serializers.ChoiceField(
        choices=UserSettings.Currency.choices, required=False
    )
    language = serializers.ChoiceField(
        choices=UserSettings.Language.choices, required=False
    )
    timezone = serializers.CharField(
        max_length=64,
        required=False,
        validators=[validate_timezone_name],
    )
    email_notifications = serializers.BooleanField(required=False)
    push_notifications = serializers.BooleanField(required=False)
    settlement_reminders = serializers.BooleanField(required=False)
    profile_visible_to_group_members = serializers.BooleanField(required=False)
    two_factor_enabled = serializers.BooleanField(required=False)

    # Read-only camelCase mirrors for the frontend UserSettings type.
    emailNotifications = serializers.BooleanField(
        source="email_notifications", read_only=True
    )
    pushNotifications = serializers.BooleanField(
        source="push_notifications", read_only=True
    )
    settlementReminders = serializers.BooleanField(
        source="settlement_reminders", read_only=True
    )
    profileVisibleToGroupMembers = serializers.BooleanField(
        source="profile_visible_to_group_members", read_only=True
    )
    twoFactorEnabled = serializers.BooleanField(
        source="two_factor_enabled", read_only=True
    )

    class Meta:
        model = UserSettings
        fields = (
            "currency",
            "email_notifications",
            "push_notifications",
            "settlement_reminders",
            "language",
            "timezone",
            "profile_visible_to_group_members",
            "two_factor_enabled",
            "emailNotifications",
            "pushNotifications",
            "settlementReminders",
            "profileVisibleToGroupMembers",
            "twoFactorEnabled",
            "updated_at",
        )
        read_only_fields = ("updated_at",)

    def prepare_aliased_data(self, data):
        for key in ("currency", "language"):
            value = data.get(key)
            if isinstance(value, str):
                data[key] = value.strip().upper() if key == "currency" else value.strip().lower()
        timezone_value = data.get("timezone")
        if isinstance(timezone_value, str):
            data["timezone"] = timezone_value.strip()
        return data


class ProfileSerializer(UserSerializer):
    """Profile response: account details plus preferences and security settings.

    Extends ``UserSerializer`` so all existing profile fields stay unchanged
    while currency/notification preferences (``settings``) and security/privacy
    flags (``security``) are available from the same endpoint.
    """

    settings = serializers.SerializerMethodField()
    security = serializers.SerializerMethodField()

    class Meta(UserSerializer.Meta):
        fields = UserSerializer.Meta.fields + ("settings", "security")
        read_only_fields = fields

    def get_settings(self, obj):
        user_settings = services.get_user_settings(obj)
        return {
            "currency": user_settings.currency,
            "email_notifications": user_settings.email_notifications,
            "push_notifications": user_settings.push_notifications,
            "settlement_reminders": user_settings.settlement_reminders,
            "language": user_settings.language,
            "timezone": user_settings.timezone,
            "profile_visible_to_group_members": user_settings.profile_visible_to_group_members,
            "two_factor_enabled": user_settings.two_factor_enabled,
            "emailNotifications": user_settings.email_notifications,
            "pushNotifications": user_settings.push_notifications,
            "settlementReminders": user_settings.settlement_reminders,
            "profileVisibleToGroupMembers": user_settings.profile_visible_to_group_members,
            "twoFactorEnabled": user_settings.two_factor_enabled,
        }

    def get_security(self, obj):
        user_settings = services.get_user_settings(obj)
        last_login = obj.last_login.isoformat() if obj.last_login else None
        return {
            "two_factor_enabled": user_settings.two_factor_enabled,
            "twoFactorEnabled": user_settings.two_factor_enabled,
            "profile_visible_to_group_members": user_settings.profile_visible_to_group_members,
            "profileVisibleToGroupMembers": user_settings.profile_visible_to_group_members,
            "has_usable_password": obj.has_usable_password(),
            "hasUsablePassword": obj.has_usable_password(),
            "last_login": last_login,
            "lastLogin": last_login,
            "password_change_endpoint": "/api/auth/change-password/",
            "passwordChangeEndpoint": "/api/auth/change-password/",
        }
