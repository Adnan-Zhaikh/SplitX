"""
Serializers for QR / manual invitations.

Three shapes:
* ``InvitationCreateSerializer`` - validates admin input for creating an invite.
* ``InvitationAdminSerializer`` - returned to group admins (create/cancel); it
  includes the token, invitation URL and (for QR invitations) a PNG data-URI QR
  code.
* ``InvitationPreviewSerializer`` - safe, limited view for any authenticated
  holder of a token (GET ``/api/invitations/{token}/`` and the accept response).
  It never exposes the raw token or the inviter's email, and masks a restricted
  invitation's email unless it matches the requesting user.
"""

from rest_framework import serializers

from apps.accounts.serializers import AliasInputMixin
from apps.groups.models import Group
from apps.groups.serializers import avatar_url_for_user, image_url_for_group

from . import services
from .models import Invitation


# ---------------------------------------------------------------------------
# Nested summaries (no private fields beyond what the holder may see)
# ---------------------------------------------------------------------------


class InviterSerializer(serializers.Serializer):
    """Minimal inviter summary: id, display name, username and avatar."""

    id = serializers.IntegerField(read_only=True)
    name = serializers.SerializerMethodField()
    username = serializers.CharField(read_only=True)
    avatar_url = serializers.SerializerMethodField()
    avatarUrl = serializers.SerializerMethodField()

    def get_name(self, obj):
        return obj.full_name or obj.username

    def get_avatar_url(self, obj):
        return avatar_url_for_user(obj, self.context.get("request"))

    def get_avatarUrl(self, obj):
        return self.get_avatar_url(obj)


class InvitationGroupSerializer(serializers.ModelSerializer):
    """Public preview of the group an invitation points to (no member list)."""

    image_url = serializers.SerializerMethodField()
    imageUrl = serializers.SerializerMethodField()
    member_count = serializers.SerializerMethodField()

    class Meta:
        model = Group
        fields = (
            "id",
            "name",
            "description",
            "image_url",
            "imageUrl",
            "currency",
            "member_count",
        )
        read_only_fields = fields

    def get_image_url(self, obj):
        return image_url_for_group(obj, self.context.get("request"))

    def get_imageUrl(self, obj):
        return self.get_image_url(obj)

    def get_member_count(self, obj):
        return obj.members.filter(is_active=True).count()


# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------


class InvitationCreateSerializer(AliasInputMixin, serializers.Serializer):
    """Validate invitation creation input.

    ``invitation_type`` defaults to ``manual`` when an email is supplied and
    ``qr`` otherwise.  Manual invitations require an email address; QR
    invitations may optionally include one to restrict who can accept.
    """

    input_aliases = {
        "type": "invitation_type",
        "invitationType": "invitation_type",
        "groupId": "group",
        "group_id": "group",
    }

    group = serializers.PrimaryKeyRelatedField(queryset=Group.objects.all())
    invitation_type = serializers.ChoiceField(
        choices=Invitation.InvitationType.choices,
        required=False,
    )
    email = serializers.EmailField(required=False, allow_blank=True, allow_null=True)

    def prepare_aliased_data(self, data):
        invitation_type = data.get("invitation_type")
        if isinstance(invitation_type, str):
            data["invitation_type"] = invitation_type.strip().lower()
        email = data.get("email")
        if isinstance(email, str):
            data["email"] = email.strip().lower()
        return data

    def validate(self, attrs):
        attrs = super().validate(attrs)
        email = attrs.get("email") or None
        invitation_type = attrs.get("invitation_type")
        if not invitation_type:
            invitation_type = (
                Invitation.InvitationType.MANUAL if email else Invitation.InvitationType.QR
            )
        if invitation_type == Invitation.InvitationType.MANUAL and not email:
            raise serializers.ValidationError(
                {"email": ["An email address is required for manual invitations."]}
            )
        attrs["invitation_type"] = invitation_type
        attrs["email"] = email
        return attrs


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------


class InvitationAdminSerializer(serializers.ModelSerializer):
    """Full invitation details for group admins (create and cancel responses)."""

    group = serializers.IntegerField(source="group_id", read_only=True)
    groupId = serializers.IntegerField(source="group_id", read_only=True)
    group_name = serializers.CharField(source="group.name", read_only=True)
    groupName = serializers.CharField(source="group.name", read_only=True)
    invited_by = serializers.IntegerField(source="invited_by_id", read_only=True)
    invitedBy = serializers.IntegerField(source="invited_by_id", read_only=True)
    inviter = InviterSerializer(source="invited_by", read_only=True)
    email = serializers.EmailField(read_only=True, allow_null=True)
    token = serializers.CharField(read_only=True)
    code = serializers.CharField(source="token", read_only=True)
    invitation_type = serializers.CharField(read_only=True)
    invitationType = serializers.CharField(source="invitation_type", read_only=True)
    status = serializers.SerializerMethodField()
    is_expired = serializers.SerializerMethodField()
    is_email_restricted = serializers.SerializerMethodField()
    expiresAt = serializers.DateTimeField(source="expires_at", read_only=True)
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    invite_url = serializers.SerializerMethodField()
    inviteUrl = serializers.SerializerMethodField()
    qr_code = serializers.SerializerMethodField()
    qrCode = serializers.SerializerMethodField()

    class Meta:
        model = Invitation
        fields = (
            "id",
            "group",
            "groupId",
            "group_name",
            "groupName",
            "invited_by",
            "invitedBy",
            "inviter",
            "email",
            "token",
            "code",
            "invitation_type",
            "invitationType",
            "status",
            "is_expired",
            "is_email_restricted",
            "expires_at",
            "expiresAt",
            "created_at",
            "createdAt",
            "invite_url",
            "inviteUrl",
            "qr_code",
            "qrCode",
        )
        read_only_fields = fields

    def get_status(self, obj):
        return services.effective_status(obj)

    def get_is_expired(self, obj):
        return services.effective_status(obj) == Invitation.Status.EXPIRED

    def get_is_email_restricted(self, obj):
        return bool(obj.email)

    def get_invite_url(self, obj):
        return services.build_invite_url(obj.token)

    def get_inviteUrl(self, obj):
        return self.get_invite_url(obj)

    def get_qr_code(self, obj):
        if obj.invitation_type != Invitation.InvitationType.QR:
            return None
        cache = getattr(self, "_qr_cache_store", None)
        if cache is None:
            cache = {}
            self._qr_cache_store = cache
        if obj.pk not in cache:
            cache[obj.pk] = services.generate_qr_code_data_uri(
                services.build_invite_url(obj.token)
            )
        return cache[obj.pk]

    def get_qrCode(self, obj):
        return self.get_qr_code(obj)


class InvitationPreviewSerializer(serializers.ModelSerializer):
    """Limited invitation view for authenticated holders of the token."""

    group = InvitationGroupSerializer(read_only=True)
    groupId = serializers.IntegerField(source="group_id", read_only=True)
    inviter = InviterSerializer(source="invited_by", read_only=True)
    invited_by = serializers.IntegerField(source="invited_by_id", read_only=True)
    invitedBy = serializers.IntegerField(source="invited_by_id", read_only=True)
    invitation_type = serializers.CharField(read_only=True)
    invitationType = serializers.CharField(source="invitation_type", read_only=True)
    status = serializers.SerializerMethodField()
    is_expired = serializers.SerializerMethodField()
    is_email_restricted = serializers.SerializerMethodField()
    email = serializers.SerializerMethodField()
    expiresAt = serializers.DateTimeField(source="expires_at", read_only=True)
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    can_accept = serializers.SerializerMethodField()

    class Meta:
        model = Invitation
        fields = (
            "id",
            "group",
            "groupId",
            "inviter",
            "invited_by",
            "invitedBy",
            "invitation_type",
            "invitationType",
            "status",
            "is_expired",
            "is_email_restricted",
            "email",
            "expires_at",
            "expiresAt",
            "created_at",
            "createdAt",
            "can_accept",
        )
        read_only_fields = fields

    def get_status(self, obj):
        return services.effective_status(obj)

    def get_is_expired(self, obj):
        return services.effective_status(obj) == Invitation.Status.EXPIRED

    def get_is_email_restricted(self, obj):
        return bool(obj.email)

    def get_email(self, obj):
        """Full email for the matching invitee, otherwise a masked version."""
        if not obj.email:
            return None
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if (
            user
            and getattr(user, "is_authenticated", False)
            and (user.email or "").lower() == obj.email.lower()
        ):
            return obj.email
        return services.mask_email(obj.email)

    def get_can_accept(self, obj):
        request = self.context.get("request")
        user = getattr(request, "user", None)
        return services.can_accept(obj, user)
