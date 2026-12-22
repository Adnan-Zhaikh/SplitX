"""
Group API views.

All group routes are explicit actions on a single DRF ``ModelViewSet``
(``GroupViewSet``) mapped in ``urls.py`` so only the intended endpoints exist:

    GET    /api/groups/                               list my groups
    POST   /api/groups/                               create group (creator = admin)
    GET    /api/groups/{id}/                          group detail (members only)
    PATCH  /api/groups/{id}/                          update group (admins only)
    DELETE /api/groups/{id}/                          delete group (admins only)
    GET    /api/groups/{id}/members/                  list active members
    POST   /api/groups/{id}/members/                  add member (admins only)
    DELETE /api/groups/{id}/members/{user_id}/        remove member (admins), or leave (self)

Access control is layered:
  * ``get_queryset`` only returns groups where the caller has an active
    membership, so non-members receive 404 (group existence is not leaked).
  * ``IsGroupMember`` / ``IsGroupAdmin`` object permissions run in
    ``get_object()`` and return 403 for members without the required role.
"""

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from . import services
from .models import Group
from .permissions import IsGroupAdmin, IsGroupMember
from .serializers import (
    GroupMemberCreateSerializer,
    GroupMemberSerializer,
    GroupSerializer,
    GroupWriteSerializer,
)


class GroupViewSet(ModelViewSet):
    """ModelViewSet backing every ``/api/groups/*`` endpoint."""

    queryset = Group.objects.all()
    serializer_class = GroupSerializer
    permission_classes = [IsAuthenticated]

    ADMIN_ACTIONS = {"partial_update", "destroy", "add_member"}
    # ``remove_member`` needs membership only: any member may remove *themselves*
    # (leave the group); removing someone else is re-checked as admin-only below.
    MEMBER_ACTIONS = {"retrieve", "members", "remove_member"}

    def get_queryset(self):
        """Only groups the requesting user actively belongs to."""
        user = self.request.user
        if not (user and user.is_authenticated):
            return Group.objects.none()
        return (
            Group.objects.with_active_members()
            .filter(members__user=user, members__is_active=True)
            .distinct()
        )

    def get_permissions(self):
        action = getattr(self, "action", None)
        # Unmapped methods (e.g. PUT on a detail route) must return 405, not 403.
        if action is None:
            return []
        if action in self.ADMIN_ACTIONS:
            return [IsAuthenticated(), IsGroupAdmin()]
        if action in self.MEMBER_ACTIONS:
            return [IsAuthenticated(), IsGroupMember()]
        return [IsAuthenticated()]

    # ------------------------------------------------------------------
    # Group CRUD
    # ------------------------------------------------------------------

    def create(self, request, *args, **kwargs):
        """POST /api/groups/ -> 201 with the new group; caller becomes admin."""
        serializer = GroupWriteSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        group = services.create_group(user=request.user, data=serializer.validated_data)
        group = self.get_queryset().get(pk=group.pk)
        return Response(
            GroupSerializer(group, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    def partial_update(self, request, *args, **kwargs):
        """PATCH /api/groups/{id}/ -> admins only."""
        group = self.get_object()
        serializer = GroupWriteSerializer(
            group,
            data=request.data,
            partial=True,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        group = services.update_group(group, serializer.validated_data)
        group = self.get_queryset().get(pk=group.pk)
        return Response(
            GroupSerializer(group, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )

    def perform_destroy(self, instance):
        services.delete_group(instance)

    # ------------------------------------------------------------------
    # Members
    # ------------------------------------------------------------------

    def members(self, request, pk=None):
        """GET /api/groups/{id}/members/ -> active members (any active member)."""
        group = self.get_object()
        members = services.get_active_members(group)
        return Response(
            GroupMemberSerializer(members, many=True, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )

    def add_member(self, request, pk=None):
        """POST /api/groups/{id}/members/ -> 201 membership (admins only)."""
        group = self.get_object()
        serializer = GroupMemberCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        membership = services.add_group_member(
            group=group,
            user=serializer.validated_data["user"],
            role=serializer.validated_data["role"],
        )
        return Response(
            GroupMemberSerializer(membership, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    def remove_member(self, request, pk=None, user_id=None):
        """DELETE /api/groups/{id}/members/{user_id}/ -> 204.

        Admins can remove any member; every member can remove themselves.
        """
        group = self.get_object()
        if str(user_id) != str(request.user.pk):
            services.require_group_admin(group, request.user)
        services.remove_group_member(group=group, target_user_id=user_id)
        return Response(status=status.HTTP_204_NO_CONTENT)
