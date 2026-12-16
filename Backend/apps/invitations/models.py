"""
Invitation model for joining a group via QR code or an email-restricted link.

Security notes
--------------
* ``token`` is generated with ``secrets.token_urlsafe(32)`` (~256 bits of
  entropy) and is unique at the database level.
* ``email`` is optional.  When set, the invitation is email-restricted and only
  an account with that email address (case-insensitive) may accept it.  Manual
  invitations always carry an email; QR invitations may optionally be
  restricted to one too.
* Database check constraints keep ``status``/``invitation_type`` valid and
  guarantee that manual invitations always have a non-empty email.
"""

import secrets

from django.conf import settings
from django.db import models
from django.utils import timezone


def generate_invitation_token() -> str:
    """Return a cryptographically secure URL-safe token (256 bits)."""
    return secrets.token_urlsafe(32)


class Invitation(models.Model):
    """A single-use, optionally expiring invitation to join a group."""

    class InvitationType(models.TextChoices):
        QR = "qr", "QR code"
        MANUAL = "manual", "Manual"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        EXPIRED = "expired", "Expired"
        CANCELLED = "cancelled", "Cancelled"

    group = models.ForeignKey(
        "groups.Group",
        on_delete=models.CASCADE,
        related_name="invitations",
    )
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_invitations",
    )
    email = models.EmailField(blank=True, null=True)
    token = models.CharField(
        max_length=64,
        unique=True,
        default=generate_invitation_token,
        editable=False,
    )
    invitation_type = models.CharField(
        max_length=10,
        choices=InvitationType.choices,
        default=InvitationType.QR,
    )
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
    )
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(invitation_type__in=["qr", "manual"]),
                name="invitation_type_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    status__in=["pending", "accepted", "expired", "cancelled"]
                ),
                name="invitation_status_valid",
            ),
            # Manual invitations must always have a non-empty target email.
            models.CheckConstraint(
                condition=models.Q(invitation_type="qr")
                | (models.Q(email__isnull=False) & ~models.Q(email="")),
                name="invitation_manual_requires_email",
            ),
        ]
        indexes = [
            models.Index(
                fields=["group", "status"],
                name="invitation_group_status_idx",
            ),
            models.Index(fields=["email"], name="invitation_email_idx"),
        ]

    @property
    def is_expired(self) -> bool:
        """True when the invitation is marked expired or is pending past its expiry."""
        if self.status == self.Status.EXPIRED:
            return True
        return (
            self.status == self.Status.PENDING
            and self.expires_at <= timezone.now()
        )

    def __str__(self) -> str:
        return f"{self.invitation_type} invitation for {self.group} ({self.status})"
