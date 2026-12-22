"""
Authentication, profile, settings and token services for the accounts app.

Views and serializers stay thin; business rules and cookie/CSRF handling live
here so they are reused consistently by login, register, refresh and logout.
"""

import hmac
import secrets

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.models import update_last_login
from django.core.files.storage import default_storage
from django.db import transaction
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .models import UserSettings

User = get_user_model()


class InvalidCredentials(APIException):
    """Raised for any failed login so callers cannot enumerate accounts."""

    status_code = status.HTTP_401_UNAUTHORIZED
    default_detail = "Invalid email or password."
    default_code = "invalid_credentials"


class CsrfVerificationFailed(APIException):
    """Raised when a cookie-authenticated request is missing a valid CSRF token."""

    status_code = status.HTTP_403_FORBIDDEN
    default_detail = (
        "CSRF verification failed. Send the X-CSRF-Token header matching the "
        "splitx_csrf_token cookie."
    )
    default_code = "csrf_failed"


# ---------------------------------------------------------------------------
# Registration and authentication
# ---------------------------------------------------------------------------


def register_user(*, email, password, full_name, username=None, phone_number=""):
    """Create a user (and their settings row via signal) and return it."""
    with transaction.atomic():
        return User.objects.create_user(
            email=email,
            password=password,
            full_name=(full_name or "").strip(),
            username=(username or "").strip() or None,
            phone_number=(phone_number or "").strip(),
        )


def authenticate_user(request, *, email, password):
    """Authenticate by email + password, raising a generic 401 on failure."""
    user = authenticate(
        request=request,
        username=(email or "").strip().lower(),
        password=password,
    )
    if user is None or not user.is_active:
        raise InvalidCredentials()
    return user


def issue_tokens_for_user(user):
    """Return ``(refresh_token, access_token_string)`` for a user."""
    refresh = RefreshToken.for_user(user)
    return refresh, str(refresh.access_token)


def access_token_expires_in() -> int:
    """Access token lifetime in seconds, for the ``expires_in`` field."""
    return int(settings.SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"].total_seconds())


def blacklist_refresh_token(token: str) -> bool:
    """Blacklist a refresh token if possible. Invalid/expired tokens are ignored."""
    if not token:
        return False
    try:
        RefreshToken(token).blacklist()
        return True
    except TokenError:
        return False


def revoke_all_refresh_tokens(user) -> None:
    """Blacklist every outstanding refresh token for ``user`` (best effort)."""
    from rest_framework_simplejwt.token_blacklist.models import (
        BlacklistedToken,
        OutstandingToken,
    )

    for outstanding in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=outstanding)


def set_user_password(user, new_password: str):
    """Set a new password and revoke existing refresh tokens.

    Existing stateless access tokens stay valid until they expire (at most
    ``ACCESS_TOKEN_LIFETIME``), which is the usual JWT trade-off.
    """
    with transaction.atomic():
        user.set_password(new_password)
        user.save(update_fields=["password", "updated_at"])
        revoke_all_refresh_tokens(user)
    return user


def touch_last_login(user) -> None:
    """Update ``last_login`` after a successful interactive login."""
    update_last_login(None, user)


# ---------------------------------------------------------------------------
# Cookies and CSRF
# ---------------------------------------------------------------------------


def _refresh_cookie_max_age() -> int:
    return int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds())


def set_refresh_cookie(response, refresh_token) -> None:
    """Store the refresh token in an HttpOnly, SameSite cookie.

    JavaScript can never read this cookie; browsers only send it to the auth
    endpoints under ``JWT_REFRESH_COOKIE_PATH``.
    """
    response.set_cookie(
        key=settings.JWT_REFRESH_COOKIE_NAME,
        value=str(refresh_token),
        max_age=_refresh_cookie_max_age(),
        path=settings.JWT_REFRESH_COOKIE_PATH,
        secure=settings.JWT_COOKIE_SECURE,
        httponly=True,
        samesite=settings.JWT_REFRESH_COOKIE_SAMESITE,
    )


def set_csrf_cookie(response) -> str:
    """Issue a fresh, JS-readable CSRF token bound to this browser."""
    token = secrets.token_urlsafe(32)
    response.set_cookie(
        key=settings.JWT_CSRF_COOKIE_NAME,
        value=token,
        max_age=_refresh_cookie_max_age(),
        path="/",
        secure=settings.JWT_COOKIE_SECURE,
        httponly=False,
        samesite=settings.JWT_REFRESH_COOKIE_SAMESITE,
    )
    return token


def set_auth_cookies(response, refresh_token) -> str:
    """Set both the HttpOnly refresh cookie and the double-submit CSRF cookie.

    Returns the CSRF token.  The API also puts it in the JSON body: when the
    frontend runs on a different origin than the API, JavaScript cannot read the
    API's cookie, so it needs the value from the response to echo it back in the
    ``X-CSRF-Token`` header.  This is safe because a cross-site attacker cannot
    read the response body.
    """
    set_refresh_cookie(response, refresh_token)
    return set_csrf_cookie(response)


def clear_auth_cookies(response) -> None:
    """Remove the refresh and CSRF cookies (used on logout/password change)."""
    response.delete_cookie(
        key=settings.JWT_REFRESH_COOKIE_NAME,
        path=settings.JWT_REFRESH_COOKIE_PATH,
        samesite=settings.JWT_REFRESH_COOKIE_SAMESITE,
    )
    response.delete_cookie(
        key=settings.JWT_CSRF_COOKIE_NAME,
        path="/",
        samesite=settings.JWT_REFRESH_COOKIE_SAMESITE,
    )


def verify_csrf_header(request) -> None:
    """Double-submit CSRF check: header value must match the CSRF cookie.

    Required whenever the refresh token is taken from the HttpOnly cookie, so a
    cross-site form or fetch cannot silently refresh or revoke a session.
    """
    cookie_token = request.COOKIES.get(settings.JWT_CSRF_COOKIE_NAME, "")
    header_token = request.headers.get(settings.JWT_CSRF_HEADER_NAME, "")
    if not cookie_token or not header_token:
        raise CsrfVerificationFailed()
    if not hmac.compare_digest(str(cookie_token), str(header_token)):
        raise CsrfVerificationFailed()


# ---------------------------------------------------------------------------
# Account deletion
# ---------------------------------------------------------------------------


class AccountDeletionBlocked(APIException):
    """Raised when an account still has money outstanding in a group."""

    status_code = status.HTTP_409_CONFLICT
    default_detail = (
        "Settle your outstanding balances before deleting your account."
    )
    default_code = "account_deletion_blocked"


def delete_account(user) -> None:
    """Delete (anonymise) ``user``'s account.

    Expenses and settlements reference users, so hard-deleting a user would
    destroy other members' records.  Instead the account is anonymised and
    deactivated, which removes all personal data while keeping group history
    intact.

    * Blocked with 409 while the user has a non-zero balance in any group.
    * Groups where the user is the only active member are deleted.
    * Groups where the user is the only admin hand the admin role to the
      longest-standing other member.
    """
    from apps.groups.models import Group, GroupMember
    from apps.groups.services import delete_group
    from apps.settlements.services import build_group_ledger

    memberships = list(
        GroupMember.objects.filter(user=user, is_active=True).select_related("group")
    )
    for membership in memberships:
        ledger = build_group_ledger(membership.group)
        if ledger["balances"].get(user.id, 0) != 0:
            raise AccountDeletionBlocked(
                f"You still have an unsettled balance in \"{membership.group.name}\". "
                "Settle up before deleting your account."
            )

    with transaction.atomic():
        for membership in memberships:
            group = membership.group
            others = list(
                GroupMember.objects.filter(group=group, is_active=True)
                .exclude(user=user)
                .order_by("joined_at", "id")
            )
            if not others:
                delete_group(Group.objects.get(pk=group.pk))
                continue
            if membership.role == GroupMember.Role.ADMIN and not any(
                other.role == GroupMember.Role.ADMIN for other in others
            ):
                others[0].role = GroupMember.Role.ADMIN
                others[0].save(update_fields=["role"])
            membership.is_active = False
            membership.save(update_fields=["is_active"])

        revoke_all_refresh_tokens(user)

        picture_name = user.profile_picture.name if user.profile_picture else None
        user.is_active = False
        user.email = f"deleted-{user.pk}@deleted.splitx.invalid"
        user.username = f"deleted-{user.pk}"
        user.full_name = "Deleted user"
        user.phone_number = ""
        user.profile_picture = None
        user.avatar_preset = ""
        user.set_unusable_password()
        user.save()

    if picture_name:
        try:
            default_storage.delete(picture_name)
        except OSError:
            pass


# ---------------------------------------------------------------------------
# Profile and settings
# ---------------------------------------------------------------------------


def update_profile(user, validated_data):
    """Apply validated profile changes, deleting replaced/removed pictures."""
    data = dict(validated_data)
    remove_picture = bool(data.pop("remove_profile_picture", False))
    picture_supplied = "profile_picture" in data
    new_picture = data.get("profile_picture")
    clear_picture = remove_picture or (picture_supplied and new_picture is None)
    if remove_picture:
        data.pop("profile_picture", None)

    old_picture_name = user.profile_picture.name if user.profile_picture else None

    for field, value in data.items():
        setattr(user, field, value)
    if clear_picture:
        user.profile_picture = None

    user.save()

    replaced = picture_supplied and new_picture is not None and user.profile_picture.name != old_picture_name
    if old_picture_name and (clear_picture or replaced):
        try:
            default_storage.delete(old_picture_name)
        except OSError:
            # Removing an already-missing file must not fail the profile update.
            pass
    return user


def get_user_settings(user) -> UserSettings:
    """Return the user's settings row, creating it if it somehow does not exist."""
    user_settings, _ = UserSettings.objects.get_or_create(user=user)
    return user_settings
