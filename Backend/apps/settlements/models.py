"""
Settlement model.

A ``Settlement`` records a real payment between two members of a group.  The
model stores both the payer (``paid_by``) and the receiver (``paid_to``), the
amount in the group currency and a status:

* ``pending``   - recorded but not verified yet; does **not** reduce balances.
* ``completed`` - verified payment; reduces the payer's debt / the receiver's
                  credit in outstanding balance calculations.
* ``cancelled`` - cancelled before completion; ignored by balances and kept in
                  history for auditability.

Suggested transfers returned by the API are never stored; only records created
through ``POST /api/settlements/record/`` exist in the database.
"""

from decimal import Decimal

from django.conf import settings
from django.db import models

from apps.accounts.models import UserSettings


class Settlement(models.Model):
    """One recorded payment from a group member to another group member."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    group = models.ForeignKey(
        "groups.Group",
        on_delete=models.CASCADE,
        related_name="settlements",
    )
    paid_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="settlements_paid",
        help_text="Member who sent the money.",
    )
    paid_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="settlements_received",
        help_text="Member who received the money.",
    )
    amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        help_text="Amount paid; must be greater than zero.",
    )
    currency = models.CharField(
        max_length=3,
        choices=UserSettings.Currency.choices,
        default=UserSettings.Currency.USD,
        help_text="Must match the group currency.",
    )
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
    )
    payment_method = models.CharField(max_length=50, blank=True, default="")
    note = models.TextField(blank=True, default="")
    paid_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When the payment was completed (set by the completion workflow).",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=Decimal("0")),
                name="settlement_amount_positive",
            ),
            models.CheckConstraint(
                condition=~models.Q(paid_by=models.F("paid_to")),
                name="settlement_parties_differ",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["pending", "completed", "cancelled"]),
                name="settlement_status_valid",
            ),
        ]
        indexes = [
            models.Index(
                fields=["group", "status"],
                name="settlement_group_status_idx",
            ),
            models.Index(
                fields=["group", "-created_at"],
                name="settlement_group_created_idx",
            ),
            models.Index(
                fields=["paid_by", "-created_at"],
                name="settlement_payer_created_idx",
            ),
            models.Index(
                fields=["paid_to", "-created_at"],
                name="settlement_payee_created_idx",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"{self.paid_by} -> {self.paid_to}: {self.amount} {self.currency} "
            f"({self.status})"
        )
