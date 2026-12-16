"""
Serializers and response presenters for the settlements app.

* ``SettlementRecordSerializer`` validates ``POST /api/settlements/record/``
  input (accepting snake_case and the camelCase aliases used by the frontend).
* ``SettlementSerializer`` renders a settlement record with nested user
  summaries (``from``/``to`` plus ``from_user``/``to_user`` and id aliases).
* The ``serialize_*`` helpers shape balance, suggestion and summary payloads
  with both snake_case and camelCase keys; monetary values are 2-decimal
  strings, matching the expenses API.
"""

from decimal import Decimal, InvalidOperation

from django.contrib.auth import get_user_model
from rest_framework import serializers

from apps.accounts.models import UserSettings
from apps.accounts.serializers import AliasInputMixin
from apps.groups.models import Group
from apps.groups.serializers import MemberUserSerializer

from . import services
from .models import Settlement

User = get_user_model()

ZERO = Decimal("0.00")


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------


def format_money(value) -> str:
    """Format a monetary value as a 2-decimal string (``"1100.00"``)."""
    if value is None:
        value = ZERO
    try:
        decimal_value = value if isinstance(value, Decimal) else Decimal(str(value))
        if not decimal_value.is_finite():
            decimal_value = ZERO
    except (InvalidOperation, TypeError, ValueError):
        decimal_value = ZERO
    return f"{decimal_value.quantize(Decimal('0.01')):.2f}"


def serialize_user(user, request=None) -> dict:
    """Compact user summary (id, name, email, avatarUrl, ...)."""
    if user is None:
        return None
    return dict(MemberUserSerializer(user, context={"request": request}).data)


# ---------------------------------------------------------------------------
# Settlement output
# ---------------------------------------------------------------------------


class SettlementSerializer(serializers.ModelSerializer):
    """Read representation of a recorded settlement."""

    group = serializers.IntegerField(source="group_id", read_only=True)
    groupId = serializers.IntegerField(source="group_id", read_only=True)
    group_name = serializers.CharField(source="group.name", read_only=True)
    groupName = serializers.CharField(source="group.name", read_only=True)

    paid_by = serializers.IntegerField(source="paid_by_id", read_only=True)
    paidBy = serializers.IntegerField(source="paid_by_id", read_only=True)
    paid_to = serializers.IntegerField(source="paid_to_id", read_only=True)
    paidTo = serializers.IntegerField(source="paid_to_id", read_only=True)

    from_user_id = serializers.IntegerField(source="paid_by_id", read_only=True)
    fromUserId = serializers.IntegerField(source="paid_by_id", read_only=True)
    to_user_id = serializers.IntegerField(source="paid_to_id", read_only=True)
    toUserId = serializers.IntegerField(source="paid_to_id", read_only=True)

    from_user = MemberUserSerializer(source="paid_by", read_only=True)
    to_user = MemberUserSerializer(source="paid_to", read_only=True)

    amount = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    currency = serializers.CharField(read_only=True)
    status = serializers.CharField(read_only=True)
    payment_method = serializers.CharField(read_only=True)
    paymentMethod = serializers.CharField(source="payment_method", read_only=True)
    note = serializers.CharField(read_only=True)

    paid_at = serializers.DateTimeField(read_only=True, allow_null=True)
    paidAt = serializers.DateTimeField(source="paid_at", read_only=True, allow_null=True)
    created_at = serializers.DateTimeField(read_only=True)
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)

    class Meta:
        model = Settlement
        fields = (
            "id",
            "group",
            "groupId",
            "group_name",
            "groupName",
            "paid_by",
            "paidBy",
            "paid_to",
            "paidTo",
            "from_user_id",
            "fromUserId",
            "to_user_id",
            "toUserId",
            "from_user",
            "to_user",
            "amount",
            "currency",
            "status",
            "payment_method",
            "paymentMethod",
            "note",
            "paid_at",
            "paidAt",
            "created_at",
            "createdAt",
            "updated_at",
            "updatedAt",
        )
        read_only_fields = fields

    def to_representation(self, instance):
        data = super().to_representation(instance)
        # Frontend ``Settlement`` type names the parties ``from`` and ``to``.
        data["from"] = data.get("from_user")
        data["to"] = data.get("to_user")
        return data


# ---------------------------------------------------------------------------
# Settlement input
# ---------------------------------------------------------------------------


class SettlementRecordSerializer(AliasInputMixin, serializers.Serializer):
    """Validate ``POST /api/settlements/record/`` payloads.

    Accepts snake_case and camelCase aliases, including the frontend
    ``CreateSettlementPayload`` shape ``{groupId, toUserId, amount, currency}``.
    Business rules (membership, same-group, outstanding debt, status workflow)
    are enforced in ``services.record_settlement`` inside a transaction.
    """

    input_aliases = {
        "groupId": "group",
        "group_id": "group",
        "paidBy": "paid_by",
        "paid_by_id": "paid_by",
        "fromUserId": "paid_by",
        "from_user_id": "paid_by",
        "from_user": "paid_by",
        "fromUser": "paid_by",
        "payer": "paid_by",
        "paidTo": "paid_to",
        "paid_to_id": "paid_to",
        "toUserId": "paid_to",
        "to_user_id": "paid_to",
        "to_user": "paid_to",
        "toUser": "paid_to",
        "receiver": "paid_to",
        "paymentMethod": "payment_method",
        "method": "payment_method",
        "paidAt": "paid_at",
        "settledAt": "paid_at",
    }

    group = serializers.PrimaryKeyRelatedField(
        queryset=Group.objects.all(),
        error_messages={"does_not_exist": "Group not found."},
    )
    paid_by = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        required=False,
        error_messages={"does_not_exist": "No user found with this ID."},
    )
    paid_to = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        error_messages={"does_not_exist": "No user found with this ID."},
    )
    amount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        error_messages={
            "invalid": "Enter a valid monetary amount.",
            "max_decimal_places": "Amounts can have at most 2 decimal places.",
        },
    )
    currency = serializers.ChoiceField(
        choices=UserSettings.Currency.choices,
        required=False,
        error_messages={"invalid_choice": "Unsupported currency."},
    )
    payment_method = serializers.CharField(
        max_length=50, required=False, allow_blank=True, default=""
    )
    note = serializers.CharField(
        max_length=1000, required=False, allow_blank=True, default=""
    )
    paid_at = serializers.DateTimeField(required=False, allow_null=True)
    status = serializers.ChoiceField(
        choices=[
            (Settlement.Status.PENDING, "Pending"),
            (Settlement.Status.COMPLETED, "Completed"),
        ],
        required=False,
    )

    def prepare_aliased_data(self, data):
        for key in ("currency",):
            value = data.get(key)
            if isinstance(value, str) and value.strip():
                data[key] = value.strip().upper()
        for key in ("status", "payment_method"):
            value = data.get(key)
            if isinstance(value, str):
                data[key] = value.strip().lower()
        note = data.get("note")
        if isinstance(note, str):
            data["note"] = note.strip()
        return data

    def validate_amount(self, value):
        if value is None or value <= 0:
            raise serializers.ValidationError("Amount must be greater than zero.")
        return value


# ---------------------------------------------------------------------------
# Balances / suggestions presenters
# ---------------------------------------------------------------------------


def serialize_suggestion(suggestion, ledger, request=None) -> dict:
    users = {row["user_id"]: row["user"] for row in ledger["rows"]}
    from_user = serialize_user(users.get(suggestion["from_user_id"]), request)
    to_user = serialize_user(users.get(suggestion["to_user_id"]), request)
    group = ledger["group"]
    return {
        "from": from_user,
        "to": to_user,
        "from_user": from_user,
        "to_user": to_user,
        "from_user_id": suggestion["from_user_id"],
        "to_user_id": suggestion["to_user_id"],
        "fromUserId": suggestion["from_user_id"],
        "toUserId": suggestion["to_user_id"],
        "amount": format_money(suggestion["amount"]),
        "currency": ledger["currency"],
        "group": group.id,
        "groupId": group.id,
    }


def serialize_group_balances_payload(group, user, request=None, ledger=None) -> dict:
    ledger = ledger or services.build_group_ledger(group)
    rows = []
    for row in ledger["rows"]:
        user_data = serialize_user(row["user"], request)
        balance = row["balance"]
        rows.append(
            {
                "user": user_data,
                "user_id": row["user_id"],
                "userId": row["user_id"],
                "paid": format_money(row["paid"]),
                "total_paid": format_money(row["paid"]),
                "totalPaid": format_money(row["paid"]),
                "share": format_money(row["share"]),
                "total_share": format_money(row["share"]),
                "totalShare": format_money(row["share"]),
                "settled_paid": format_money(row["settled_paid"]),
                "settledPaid": format_money(row["settled_paid"]),
                "settled_received": format_money(row["settled_received"]),
                "settledReceived": format_money(row["settled_received"]),
                "raw_balance": format_money(row["raw_balance"]),
                "rawBalance": format_money(row["raw_balance"]),
                "balance": format_money(balance),
                "amount": format_money(balance),
                "currency": ledger["currency"],
                "status": row["status"],
                "is_settled": row["status"] == "settled",
                "isSettled": row["status"] == "settled",
                "is_active_member": row["is_active_member"],
                "isActiveMember": row["is_active_member"],
            }
        )

    my_balance = ledger["balances"].get(user.id, ZERO)
    suggestions = [
        serialize_suggestion(suggestion, ledger, request)
        for suggestion in ledger["suggestions"]
    ]
    return {
        "group": group.id,
        "groupId": group.id,
        "group_name": group.name,
        "groupName": group.name,
        "currency": group.currency,
        "balances": rows,
        "my_balance": format_money(my_balance),
        "myBalance": format_money(my_balance),
        "total_owed": format_money(max(my_balance, ZERO)),
        "totalOwed": format_money(max(my_balance, ZERO)),
        "total_owes": format_money(max(-my_balance, ZERO)),
        "totalOwes": format_money(max(-my_balance, ZERO)),
        "is_settled": ledger["is_settled"],
        "allSettled": ledger["is_settled"],
        "suggestions": suggestions,
    }


def serialize_group_suggestions_payload(group, request=None, ledger=None) -> dict:
    ledger = ledger or services.build_group_ledger(group)
    suggestions = [
        serialize_suggestion(suggestion, ledger, request)
        for suggestion in ledger["suggestions"]
    ]
    return {
        "group": group.id,
        "groupId": group.id,
        "group_name": group.name,
        "groupName": group.name,
        "currency": group.currency,
        "suggestions": suggestions,
        "transfers": suggestions,
        "count": len(suggestions),
        "is_settled": ledger["is_settled"],
    }


def _summary_totals_payload(currency, total_expenses, total_owed, total_owes, owed_by_count, owes_to_count, group_count):
    net_balance = total_owed - total_owes
    return {
        "currency": currency,
        "total_expenses": format_money(total_expenses),
        "totalExpenses": format_money(total_expenses),
        "total_owed": format_money(total_owed),
        "totalOwed": format_money(total_owed),
        "total_owed_to_me": format_money(total_owed),
        "total_owes": format_money(total_owes),
        "totalOwes": format_money(total_owes),
        "total_i_owe": format_money(total_owes),
        "net_balance": format_money(net_balance),
        "netBalance": format_money(net_balance),
        "owed_by_count": owed_by_count,
        "owedByCount": owed_by_count,
        "owes_to_count": owes_to_count,
        "owesToCount": owes_to_count,
        "group_count": group_count,
        "groupCount": group_count,
    }


def serialize_summary_payload(summary, request=None) -> dict:
    totals = summary["totals"]
    payload = _summary_totals_payload(
        summary["currency"],
        totals.get("total_expenses", ZERO),
        totals["total_owed"],
        totals["total_owes"],
        len(totals["owed_by"]),
        len(totals["owes_to"]),
        summary["currency_group_count"],
    )
    payload["total_groups"] = summary["total_groups"]
    payload["totalGroups"] = summary["total_groups"]

    group = summary.get("group")
    if group is not None:
        payload.update(
            {
                "group": group.id,
                "groupId": group.id,
                "group_name": group.name,
                "groupName": group.name,
                "group_count": 1,
                "groupCount": 1,
            }
        )

    by_currency = summary.get("by_currency")
    if by_currency is not None:
        serialized = {}
        currencies = []
        for currency in sorted(by_currency):
            bucket = by_currency[currency]
            entry = _summary_totals_payload(
                currency,
                bucket.get("total_expenses", ZERO),
                bucket["total_owed"],
                bucket["total_owes"],
                len(bucket["owed_by"]),
                len(bucket["owes_to"]),
                bucket["group_count"],
            )
            serialized[currency] = entry
            currencies.append(entry)
        payload["by_currency"] = serialized
        payload["byCurrency"] = serialized
        payload["currencies"] = currencies
    return payload
