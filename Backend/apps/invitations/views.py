"""
Invitation API views.

All routes are explicit actions on a single DRF ``ModelViewSet``
(``InvitationViewSet``) mapped in ``urls.py``:

    POST /api/invitations/                     create QR or manual invitation (group admin)
    GET  /api/invitations/{token}/             preview invitation (any authenticated user)
    POST /api/invitations/{token}/accept/      accept invitation (any authenticated user)
    POST /api/invitations/{id}/cancel/         cancel invitation (group admin)

Permissions are enforced in the service layer: creating and cancelling call
``require_group_admin(group, user)`` (403 for non-admins), while accepting
validates status, expiry and the optional email restriction.
"""

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from apps.groups.serializers import GroupMemberSerializer, GroupSerializer
from apps.groups.services import require_group_admin

from . import services
from .models import Invitation
from .serializers import (
    InvitationAdminSerializer,
    InvitationCreateSerializer,
    InvitationPreviewSerializer,
)


class InvitationViewSet(ModelViewSet):
    """ModelViewSet backing every ``/api/invitations/*`` endpoint."""

    queryset = Invitation.objects.none()
    serializer_class = InvitationPreviewSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        # Generic list/retrieve are not routed; never expose a broad queryset.
        return Invitation.objects.none()

    def get_permissions(self):
        # Unmapped methods (e.g. GET on /api/invitations/) must return 405.
        if getattr(self, "action", None) is None:
            return []
        return [IsAuthenticated()]

    def create(self, request, *args, **kwargs):
        """POST /api/invitations/ -> 201 with token, invite URL and QR code."""
        serializer = InvitationCreateSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        group = serializer.validated_data["group"]
        require_group_admin(group, request.user)  # 403 unless active group admin

        invitation = services.create_invitation(
            group=group,
            invited_by=request.user,
            invitation_type=serializer.validated_data["invitation_type"],
            email=serializer.validated_data.get("email"),
        )
        # Manual invitations are emailed when INVITATION_EMAIL_ENABLED is on;
        # the link/QR data is returned in the response either way.
        services.send_invitation_email(invitation)
        return Response(
            InvitationAdminSerializer(invitation, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    def retrieve(self, request, token=None):
        """GET /api/invitations/{token}/ -> limited preview of the invitation."""
        invitation = services.get_invitation_by_token(token)
        return Response(
            InvitationPreviewSerializer(invitation, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )

    def accept(self, request, token=None):
        """POST /api/invitations/{token}/accept/ -> 200 with membership + group."""
        invitation, membership, group = services.accept_invitation(
            user=request.user, token=token
        )
        return Response(
            {
                "detail": "Invitation accepted.",
                "invitation": InvitationPreviewSerializer(
                    invitation, context={"request": request}
                ).data,
                "membership": GroupMemberSerializer(
                    membership, context={"request": request}
                ).data,
                "group": GroupSerializer(group, context={"request": request}).data,
            },
            status=status.HTTP_200_OK,
        )

    def cancel(self, request, pk=None):
        """POST /api/invitations/{id}/cancel/ -> 200 with the cancelled invitation."""
        invitation = services.cancel_invitation(user=request.user, invitation_id=pk)
        return Response(
            InvitationAdminSerializer(invitation, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )
