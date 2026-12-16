"""
Serializers for expense creation, updates and responses.

Input accepts both canonical snake_case names and the camelCase names used by
the frontend (``groupId``, ``paidBy``, ``splitType``, ``expenseDate``/``date``,
``receiptId``, ``userId``, ``shareAmount`` ...).

Split payloads look like::

    "split_type": "equal",
    "splits": [{"user": 1}, {"userId": 2}, {"user_id": 3}]

    "split_type": "exact",                # or "unequal"
    "splits": [{"user": 1, "amount": "70.00"}, {"user": 2, "share_amount": "50.00"}]

    "split_type": "percentage",
    "splits": [{"user": 1, "percentage": "60"}, {"user": 2, "percentage": "40"}]

For equal splits a plain list of user ids (``"splits": [1, 2, 3]``) is also
accepted.  All arithmetic and membership validation happens in
``apps.expenses.services``.
"""

import json
from decimal import Decimal

from django.contrib.auth import get_user_model
from rest_framework import serializers

from apps.accounts.models import UserSettings
from apps.accounts.serializers import AliasInputMixin
from apps.groups.models import Group
from apps.groups.serializers import MemberUserSerializer
from apps.receipts.models import Receipt

from .models import Expense, ExpenseSplit, SplitType

User = get_user_model()


# ---------------------------------------------------------------------------
# Split input
# ---------------------------------------------------------------------------


class ExpenseSplitInputSerializer(AliasInputMixin, serializers.Serializer):
    """One entry in the incoming ``splits`` list."""

    input_aliases = {
        "userId": "user_id",
        "user": "user_id",
        "memberId": "user_id",
        "member": "user_id",
        "shareAmount": "amount",
        "share_amount": "amount",
        "exact_amount": "amount",
        "exactAmount": "amount",
        "value": "amount",
        "percent": "percentage",
    }

    user_id = serializers.IntegerField(min_value=1)
    amount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=Decimal("0.00"),
        required=False,
    )
    percentage = serializers.DecimalField(
        max_digits=7,
        decimal_places=4,
        min_value=Decimal("0.0000"),
        max_value=Decimal("100.0000"),
        required=False,
    )

    def validate_amount(self, value):
        if value is not None and value < 0:
            raise serializers.ValidationError("Share amounts cannot be negative.")
        return value


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------


class ExpenseSplitSerializer(serializers.ModelSerializer):
    """Read representation of one member's share."""

    user = MemberUserSerializer(read_only=True)
    user_id = serializers.IntegerField(read_only=True)
    userId = serializers.IntegerField(source="user_id", read_only=True)
    share_amount = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    amount = serializers.DecimalField(
        source="share_amount", max_digits=14, decimal_places=2, read_only=True
    )
    shareAmount = serializers.DecimalField(
        source="share_amount", max_digits=14, decimal_places=2, read_only=True
    )
    percentage = serializers.DecimalField(
        max_digits=7, decimal_places=4, read_only=True, allow_null=True
    )
    split_type = serializers.CharField(read_only=True)
    splitType = serializers.CharField(source="split_type", read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)

    class Meta:
        model = ExpenseSplit
        fields = (
            "id",
            "user",
            "user_id",
            "userId",
            "share_amount",
            "shareAmount",
            "amount",
            "percentage",
            "split_type",
            "splitType",
            "created_at",
            "createdAt",
        )
        read_only_fields = fields


class ExpenseSerializer(serializers.ModelSerializer):
    """Read representation of an expense with its splits and aliases."""

    group = serializers.IntegerField(source="group_id", read_only=True)
    groupId = serializers.IntegerField(source="group_id", read_only=True)
    group_name = serializers.CharField(source="group.name", read_only=True)
    groupName = serializers.CharField(source="group.name", read_only=True)

    amount = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    currency = serializers.CharField(read_only=True)

    paid_by = serializers.IntegerField(source="paid_by_id", read_only=True)
    paidBy = serializers.IntegerField(source="paid_by_id", read_only=True)
    payer = MemberUserSerializer(source="paid_by", read_only=True)

    created_by = serializers.IntegerField(source="created_by_id", read_only=True)
    createdBy = serializers.IntegerField(source="created_by_id", read_only=True)
    creator = MemberUserSerializer(source="created_by", read_only=True)

    category = serializers.CharField(read_only=True)
    expense_date = serializers.DateField(read_only=True)
    date = serializers.DateField(source="expense_date", read_only=True)
    expenseDate = serializers.DateField(source="expense_date", read_only=True)

    receipt = serializers.IntegerField(source="receipt_id", read_only=True, allow_null=True)
    receiptId = serializers.IntegerField(source="receipt_id", read_only=True, allow_null=True)

    split_type = serializers.SerializerMethodField()
    splitType = serializers.SerializerMethodField()
    splits = ExpenseSplitSerializer(many=True, read_only=True)

    created_at = serializers.DateTimeField(read_only=True)
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)

    class Meta:
        model = Expense
        fields = (
            "id",
            "group",
            "groupId",
            "group_name",
            "groupName",
            "title",
            "description",
            "amount",
            "currency",
            "paid_by",
            "paidBy",
            "payer",
            "created_by",
            "createdBy",
            "creator",
            "category",
            "expense_date",
            "date",
            "expenseDate",
            "receipt",
            "receiptId",
            "split_type",
            "splitType",
            "splits",
            "created_at",
            "createdAt",
            "updated_at",
            "updatedAt",
        )
        read_only_fields = fields

    def _split_type(self, obj):
        return getattr(obj, "split_type", None)

    def get_split_type(self, obj):
        return self._split_type(obj)

    def get_splitType(self, obj):
        return self._split_type(obj)


# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------


class ExpenseWriteSerializer(AliasInputMixin, serializers.Serializer):
    """Validate expense creation and partial updates."""

    input_aliases = {
        "groupId": "group",
        "group_id": "group",
        "paidBy": "paid_by",
        "paid_by_id": "paid_by",
        "payer": "paid_by",
        "expenseDate": "expense_date",
        "date": "expense_date",
        "splitType": "split_type",
        "receiptId": "receipt",
        "receipt_id": "receipt",
        "participants": "splits",
    }

    group = serializers.PrimaryKeyRelatedField(queryset=Group.objects.all())
    title = serializers.CharField(max_length=200)
    description = serializers.CharField(
        required=False, allow_blank=True, max_length=2000, default=""
    )
    amount = serializers.DecimalField(
        max_digits=14, decimal_places=2, min_value=Decimal("0.01")
    )
    currency = serializers.ChoiceField(
        choices=UserSettings.Currency.choices, required=False
    )
    paid_by = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), required=False
    )
    category = serializers.CharField(
        required=False, allow_blank=True, max_length=50, default=""
    )
    expense_date = serializers.DateField(required=False)
    receipt = serializers.PrimaryKeyRelatedField(
        queryset=Receipt.objects.all(), required=False, allow_null=True
    )
    split_type = serializers.ChoiceField(choices=SplitType.choices, required=False)
    splits = ExpenseSplitInputSerializer(many=True, required=False, allow_empty=False)

    def prepare_aliased_data(self, data):
        for key in ("currency",):
            value = data.get(key)
            if isinstance(value, str) and value.strip():
                data[key] = value.strip().upper()
        for key in ("split_type",):
            value = data.get(key)
            if isinstance(value, str) and value.strip():
                data[key] = value.strip().lower()
        for key in ("title", "description", "category"):
            value = data.get(key)
            if isinstance(value, str):
                data[key] = value.strip()
        value = data.get("category")
        if isinstance(value, str):
            data["category"] = value.lower()

        splits = data.get("splits")
        if isinstance(splits, str):
            try:
                splits = json.loads(splits)
            except (TypeError, ValueError):
                raise serializers.ValidationError(
                    {"splits": ["Splits must be a JSON array."]}
                ) from None
            data["splits"] = splits
        if isinstance(splits, (list, tuple)):
            normalized = []
            for item in splits:
                if isinstance(item, bool):
                    normalized.append(item)
                elif isinstance(item, int):
                    normalized.append({"user_id": item})
                elif isinstance(item, str) and item.strip().isdigit():
                    normalized.append({"user_id": int(item.strip())})
                else:
                    normalized.append(item)
            data["splits"] = normalized
        return data

    def validate(self, attrs):
        attrs = super().validate(attrs)
        instance = self.instance

        if instance is not None:
            group = attrs.get("group")
            if group is not None and group.pk != instance.group_id:
                raise serializers.ValidationError(
                    {"group": ["The group of an expense cannot be changed."]}
                )
            attrs.pop("group", None)

        splits = attrs.get("splits")
        if splits is None:
            if instance is None:
                raise serializers.ValidationError(
                    {"splits": ["This field is required."]}
                )
            return attrs

        split_type = attrs.get("split_type")
        if not split_type:
            if any("percentage" in row for row in splits):
                split_type = SplitType.PERCENTAGE
            elif any("amount" in row for row in splits):
                split_type = SplitType.EXACT
            elif instance is not None and getattr(instance, "split_type", None):
                split_type = instance.split_type
            else:
                split_type = SplitType.EQUAL
            attrs["split_type"] = split_type

        if split_type == SplitType.PERCENTAGE:
            if any("percentage" not in row for row in splits):
                raise serializers.ValidationError(
                    {
                        "splits": [
                            "Each split must include a 'percentage' value for percentage splits."
                        ]
                    }
                )
        elif split_type in (SplitType.EXACT, SplitType.UNEQUAL):
            if any("amount" not in row for row in splits):
                raise serializers.ValidationError(
                    {
                        "splits": [
                            "Each split must include an 'amount' value for exact or unequal splits."
                        ]
                    }
                )
        return attrs
