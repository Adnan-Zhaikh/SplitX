"""
Business logic for creating, previewing, accepting and cancelling invitations.

Highlights
----------
* Tokens are generated with ``secrets`` and stored uniquely; invitation URLs
  point at the frontend (``FRONTEND_BASE_URL`` + ``INVITE_LINK_PATH`` + token).
* QR codes are generated server-side with the ``qrcode`` package as PNG data
  URIs so clients can render/download them without extra configuration.
* Accepting an invitation locks the invitation row (``select_for_update``) and
  creates/reactivates the membership and marks the invitation accepted inside
  one transaction.  A token can therefore be consumed only once.
* Expired pending invitations are lazily persisted as ``expired``.
"""

import base64
import io
import logging
from datetime import timedelta
from urllib.parse import quote

import qrcode
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException

from apps.groups.models import Group, GroupMember
from apps.groups.services import AlreadyGroupMember, require_group_admin

from .models import Invitation, generate_invitation_token

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------


class InvitationNotFound(APIException):
    status_code = status.HTTP_404_NOT_FOUND
    default_detail = "Invitation not found."
    default_code = "invitation_not_found"


class InvitationExpired(APIException):
    status_code = status.HTTP_410_GONE
    default_detail = "This invitation has expired."
    default_code = "invitation_expired"


class InvitationAlreadyAccepted(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "This invitation has already been accepted."
    default_code = "invitation_already_accepted"


class InvitationCancelled(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "This invitation has been cancelled."
    default_code = "invitation_cancelled"


class AcceptedInvitationNotCancellable(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Accepted invitations cannot be cancelled."
    default_code = "invitation_not_cancellable"


class InvitationEmailMismatch(APIException):
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "This invitation was sent to a different email address."
    default_code = "invitation_email_mismatch"


class RecipientAlreadyMember(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "A user with this email is already a member of the group."
    default_code = "recipient_already_member"


# ---------------------------------------------------------------------------
# Token / URL / QR helpers
# ---------------------------------------------------------------------------


def mask_email(email: str) -> str:
    """Mask an email address for display: ``alex@example.com -> a***@example.com``."""
    if not email or "@" not in email:
        return "***"
    local, domain = email.split("@", 1)
    if not local:
        return f"***@{domain}"
    return f"{local[0]}***@{domain}"


def build_invite_url(token: str) -> str:
    """Build the frontend invitation URL embedding ``token``."""
    base = str(getattr(settings, "FRONTEND_BASE_URL", "http://localhost:3000")).rstrip("/")
    path = str(getattr(settings, "INVITE_LINK_PATH", "/invite/"))
    if not path.startswith("/"):
        path = "/" + path
    if not path.endswith("/"):
        path += "/"
    return f"{base}{path}{quote(str(token), safe='')}"


def generate_qr_code_data_uri(data: str) -> str:
    """Return a ``data:image/png;base64,...`` QR code for ``data``."""
    qr = qrcode.QRCode(
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=2,
    )
    qr.add_data(data)
    qr.make(fit=True)
    image = qr.make_image(fill_color="#0f1d40", back_color="#ffffff")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def effective_status(invitation) -> str:
    """Return the real status, treating pending-but-past-expiry as expired."""
    if (
        invitation.status == Invitation.Status.PENDING
        and invitation.expires_at <= timezone.now()
    ):
        return Invitation.Status.EXPIRED
    return invitation.status


def _expiry_from_now():
    hours = int(getattr(settings, "INVITATION_EXPIRY_HOURS", 168))
    if hours <= 0:
        hours = 168
    return timezone.now() + timedelta(hours=hours)


def send_invitation_email(invitation, *, invite_url=None):
    """Best-effort email delivery of a manual invitation.

    Emails are only sent when ``INVITATION_EMAIL_ENABLED`` is true (so local
    development and tests never require an SMTP server).  The invitation link
    is always returned by the API regardless of whether the email was sent.
    Returns ``True`` when Django's mail backend accepted the message.
    """
    if not getattr(settings, "INVITATION_EMAIL_ENABLED", False):
        return False
    if (
        invitation.invitation_type != Invitation.InvitationType.MANUAL
        or not invitation.email
    ):
        return False

    invite_url = invite_url or build_invite_url(invitation.token)
    group_name = invitation.group.name
    inviter = invitation.invited_by
    inviter_name = inviter.full_name or inviter.username
    subject = f"{inviter_name} invited you to join {group_name} on SplitX"
    message = (
        f"Hi,\n\n"
        f"{inviter_name} invited you to join the group \"{group_name}\" on SplitX.\n\n"
        f"Open this link to accept the invitation:\n{invite_url}\n\n"
        f"If you do not have a SplitX account yet, register with this email "
        f"address first and then open the link again.\n\n"
        f"If you were not expecting this invitation you can ignore this email.\n"
    )
    try:
        sent = send_mail(
            subject,
            message,
            getattr(settings, "DEFAULT_FROM_EMAIL", None) or None,
            [invitation.email],
            fail_silently=True,
        )
        return bool(sent)
    except Exception:  # pragma: no cover - defensive, mail must never break the API
        logger.exception("Failed to send invitation email for invitation %s", invitation.pk)
        return False


def _new_unique_token() -> str:
    """Generate a token that is not already present (DB unique constraint is final guard)."""
    for _ in range(5):
        token = generate_invitation_token()
        if not Invitation.objects.filter(token=token).exists():
            return token
    return generate_invitation_token()


# ---------------------------------------------------------------------------
# Create / lookup
# ---------------------------------------------------------------------------


def create_invitation(*, group, invited_by, invitation_type, email=None):
    """Create a pending QR or manual invitation.

    Callers must already have verified that ``invited_by`` is an active admin
    of ``group`` (``require_group_admin``).  A manual invitation requires an
    email address; an email belonging to an active member is rejected.
    """
    normalized_email = (email or "").strip().lower() or None
    if invitation_type == Invitation.InvitationType.MANUAL and not normalized_email:
        raise ValueError("Manual invitations require an email address.")

    if normalized_email:
        recipient_is_member = GroupMember.objects.filter(
            group=group,
            is_active=True,
            user__email__iexact=normalized_email,
        ).exists()
        if recipient_is_member:
            raise RecipientAlreadyMember()

    return Invitation.objects.create(
        group=group,
        invited_by=invited_by,
        email=normalized_email,
        token=_new_unique_token(),
        invitation_type=invitation_type,
        status=Invitation.Status.PENDING,
        expires_at=_expiry_from_now(),
    )


def _get_invitation_by_token(token, *, for_update=False):
    if for_update:
        # Lock only the invitation row itself (no joined tables) so concurrent
        # accepts on other invitations of the same group do not block.
        queryset = Invitation.objects.select_for_update()
    else:
        queryset = Invitation.objects.select_related(
            "group", "group__created_by", "invited_by"
        )
    try:
        return queryset.get(token=token)
    except Invitation.DoesNotExist:
        raise InvitationNotFound() from None


def get_invitation_by_token(token, *, mark_expired=True):
    """Fetch an invitation by token and lazily persist expiry.

    Returns the invitation regardless of status so callers can show an
    accepted/cancelled/expired state.  Unknown tokens raise ``InvitationNotFound``.
    """
    invitation = _get_invitation_by_token(token)
    if (
        mark_expired
        and invitation.status == Invitation.Status.PENDING
        and invitation.expires_at <= timezone.now()
    ):
        Invitation.objects.filter(
            pk=invitation.pk, status=Invitation.Status.PENDING
        ).update(status=Invitation.Status.EXPIRED)
        invitation.status = Invitation.Status.EXPIRED
    return invitation


def can_accept(invitation, user) -> bool:
    """Whether ``user`` could accept ``invitation`` right now (no DB writes)."""
    if not (user and getattr(user, "is_authenticated", False)):
        return False
    if effective_status(invitation) != Invitation.Status.PENDING:
        return False
    if invitation.email and invitation.email.lower() != (user.email or "").lower():
        return False
    if GroupMember.objects.filter(
        group_id=invitation.group_id, user=user, is_active=True
    ).exists():
        return False
    return True


# ---------------------------------------------------------------------------
# Accept / cancel
# ---------------------------------------------------------------------------


def accept_invitation(*, user, token):
    """Accept an invitation and return ``(invitation, membership, group)``.

    Validation order: existence -> already accepted -> cancelled -> expiry ->
    email restriction -> already a member.  All writes (membership creation or
    reactivation + status update) happen atomically while the invitation row is
    locked, so a token cannot be consumed twice by concurrent requests.
    """
    now = timezone.now()
    expired = False

    with transaction.atomic():
        invitation = _get_invitation_by_token(token, for_update=True)

        if invitation.status == Invitation.Status.ACCEPTED:
            raise InvitationAlreadyAccepted()
        if invitation.status == Invitation.Status.CANCELLED:
            raise InvitationCancelled()

        is_past_expiry = (
            invitation.status == Invitation.Status.EXPIRED
            or (
                invitation.status == Invitation.Status.PENDING
                and invitation.expires_at <= now
            )
        )
        if is_past_expiry:
            if invitation.status == Invitation.Status.PENDING:
                Invitation.objects.filter(
                    pk=invitation.pk, status=Invitation.Status.PENDING
                ).update(status=Invitation.Status.EXPIRED)
                invitation.status = Invitation.Status.EXPIRED
            expired = True
        elif invitation.email and invitation.email.lower() != (user.email or "").lower():
            raise InvitationEmailMismatch()
        elif GroupMember.objects.filter(
            group_id=invitation.group_id, user=user, is_active=True
        ).exists():
            raise AlreadyGroupMember()
        else:
            membership = (
                GroupMember.objects.select_for_update()
                .filter(group_id=invitation.group_id, user=user)
                .first()
            )
            if membership is None:
                membership = GroupMember.objects.create(
                    group_id=invitation.group_id,
                    user=user,
                    role=GroupMember.Role.MEMBER,
                    is_active=True,
                    joined_at=now,
                )
            else:
                membership.role = GroupMember.Role.MEMBER
                membership.is_active = True
                membership.joined_at = now
                membership.save(update_fields=["role", "is_active", "joined_at"])

            invitation.status = Invitation.Status.ACCEPTED
            invitation.save(update_fields=["status"])

            group = Group.objects.with_active_members().get(pk=invitation.group_id)
            membership.user = user
            return invitation, membership, group

    # Raising here (outside the atomic block) keeps the ``expired`` status
    # update committed above.  Other errors are raised before any writes, so
    # rolling them back inside the block is harmless.
    if expired:
        raise InvitationExpired()


def cancel_invitation(*, user, invitation_id):
    """Cancel a pending/expired invitation on behalf of a group admin.

    * Unknown invitation id -> 404.
    * Caller is not an active admin of the invitation's group -> 403.
    * Accepted invitations cannot be cancelled -> 409.
    * Already-cancelled invitations are returned unchanged (idempotent 200).
    """
    with transaction.atomic():
        try:
            invitation = Invitation.objects.select_for_update().get(pk=invitation_id)
        except Invitation.DoesNotExist:
            raise InvitationNotFound() from None

        require_group_admin(invitation.group, user)

        if invitation.status == Invitation.Status.ACCEPTED:
            raise AcceptedInvitationNotCancellable()
        if invitation.status == Invitation.Status.CANCELLED:
            return invitation

        invitation.status = Invitation.Status.CANCELLED
        invitation.save(update_fields=["status"])
    return invitation
