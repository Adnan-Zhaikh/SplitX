"""
Expense models.

``Expense`` stores a shared group cost and ``ExpenseSplit`` stores each
member's share.  Monetary values use ``DecimalField`` with two decimal places
(the smallest unit for the supported currencies) and amounts are validated in
``services.py`` before anything is saved.

The expense-level split type is stored on every split row (``split_type``);
``Expense.split_type`` derives it from the splits so the two can never diverge.
"""

from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.accounts.models import UserSettings


class SplitType(models.TextChoices):
    """Supported ways to divide an expense between group members."""

    EQUAL = "equal", "Equal"
    UNEQUAL = "unequal", "Unequal amounts"
    PERCENTAGE = "percentage", "Percentage"
    EXACT = "exact", "Exact amounts"


class Expense(models.Model):
    """A shared expense inside a group."""

    group = models.ForeignKey(
        "groups.Group",
        on_delete=models.CASCADE,
        related_name="expenses",
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        help_text="Total expense amount; must be greater than zero.",
    )
    currency = models.CharField(
        max_length=3,
        choices=UserSettings.Currency.choices,
        default=UserSettings.Currency.USD,
    )
    paid_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="paid_expenses",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="created_expenses",
    )
    category = models.CharField(max_length=50, blank=True, default="")
    expense_date = models.DateField(default=timezone.localdate)
    receipt = models.ForeignKey(
        "receipts.Receipt",
        on_delete=models.SET_NULL,
        related_name="expenses",
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-expense_date", "-created_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=Decimal("0")),
                name="expense_amount_positive",
            ),
        ]
        indexes = [
            models.Index(
                fields=["group", "-expense_date", "-created_at"],
                name="expense_group_date_idx",
            ),
            models.Index(
                fields=["paid_by", "-expense_date"],
                name="expense_payer_date_idx",
            ),
            models.Index(
                fields=["created_by", "-created_at"],
                name="expense_creator_created_idx",
            ),
        ]

    @property
    def split_type(self):
        """Split type of this expense (read from its split rows)."""
        for split in self.splits.all():
            return split.split_type
        return None

    def __str__(self) -> str:
        return f"{self.title} ({self.amount} {self.currency})"


class ExpenseSplit(models.Model):
    """One member's share of an expense."""

    expense = models.ForeignKey(
        Expense,
        on_delete=models.CASCADE,
        related_name="splits",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="expense_splits",
    )
    share_amount = models.DecimalField(max_digits=14, decimal_places=2)
    split_type = models.CharField(
        max_length=12,
        choices=SplitType.choices,
        default=SplitType.EQUAL,
    )
    # Only set for percentage splits; kept so percentages can be edited and
    # recalculated when the expense amount changes.
    percentage = models.DecimalField(
        max_digits=7,
        decimal_places=4,
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["expense", "user"],
                name="unique_expense_split_user",
            ),
            models.CheckConstraint(
                condition=models.Q(share_amount__gte=Decimal("0")),
                name="expense_split_share_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    split_type__in=["equal", "unequal", "percentage", "exact"]
                ),
                name="expense_split_type_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(percentage__isnull=True)
                | (
                    models.Q(percentage__gte=Decimal("0"))
                    & models.Q(percentage__lte=Decimal("100"))
                ),
                name="expense_split_percentage_range",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.user} owes {self.share_amount} for expense {self.expense_id}"
