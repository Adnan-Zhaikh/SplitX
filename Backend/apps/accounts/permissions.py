"""
Account-level DRF permissions.

Authentication (``IsAuthenticated`` / JWT) is handled globally; these classes add
object-level ownership checks that other apps can reuse too.
"""

from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsSelf(BasePermission):
    """Allow access only when the target object *is* the requesting user."""

    message = "You can only access your own account."

    def has_object_permission(self, request, view, obj):
        return bool(request.user and request.user.is_authenticated and obj == request.user)


class IsOwner(BasePermission):
    """Allow access only when the requesting user owns the object.

    The owner is read from ``owner_field`` (``user`` by default), matching both
    ``User`` and ``UserSettings`` style relations.
    """

    message = "You do not have permission to access this object."
    owner_field = "user"

    def has_object_permission(self, request, view, obj):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        owner = getattr(obj, self.owner_field, None)
        return owner is not None and getattr(owner, "pk", None) == user.pk


class IsOwnerOrReadOnly(IsOwner):
    """Read access for any authenticated user; writes are limited to the owner.

    Useful for future group/expense resources where members may read an object
    but only its creator may modify it.
    """

    def has_object_permission(self, request, view, obj):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return True
        return super().has_object_permission(request, view, obj)
