"""
Dashboard aggregation for the authenticated user.

Everything is scoped to groups where the caller has an active membership:

* groups / recent groups, each with the group's own currency, expense count and
  the caller's live balance (after completed settlements);
* total expenses, total owed to the user, total owed by the user and net
  balance, expressed in the user's preferred currency (from settings).  Other
  currencies are summarised separately under ``by_currency`` / ``byCurrency`` so
  amounts in different currencies are never added together;
* recent expenses and recent settlement activity;
* friends (other active members across the caller's groups);
* the frontend ``DashboardData`` compatible blocks (``summary``, ``groups``,
  ``transactions``, ``friends``).
"""

from decimal import Decimal

from django.db.models import Count, Prefetch

from apps.accounts.models import UserSettings
from apps.accounts.serializers import UserSerializer
from apps.expenses.models import Expense, ExpenseSplit
from apps.expenses.serializers import ExpenseSerializer
from apps.groups.models import Group
from apps.groups.serializers import GroupSerializer
from apps.groups.services import get_active_members
from apps.settlements.models import Settlement
from apps.settlements.serializers import (
    SettlementSerializer,
    format_money,
    serialize_user,
)
from apps.settlements.services import (
    build_group_ledger,
    get_preferred_currency,
)

ZERO = Decimal("0.00")
RECENT_GROUPS_LIMIT = 5
RECENT_ITEMS_LIMIT = 10

GROUP_TYPE_KEYWORDS = (
    ("trip", ("trip", "travel", "vacation", "holiday", "tour", "goa", "bali")),
    ("home", ("flat", "home", "house", "rent", "roommate", "apartment")),
    ("work", ("work", "office", "team", "company")),
    ("friends", ("friend",)),
)


def infer_group_type(group) -> str:
    """Presentation type of a group.

    Uses the type the user chose when creating the group.  Groups saved as
    "other" (including ones created before the type was stored) fall back to a
    best-effort guess from the name/description.
    """
    stored = getattr(group, "group_type", None)
    if stored and stored != "other":
        return stored
    text = f"{group.name or ''} {group.description or ''}".lower()
    for group_type, keywords in GROUP_TYPE_KEYWORDS:
        if any(keyword in text for keyword in keywords):
            return group_type
    return "other"


def _display_name(user) -> str:
    full_name = (getattr(user, "full_name", "") or "").strip()
    if full_name:
        return full_name.split()[0]
    return getattr(user, "username", "") or getattr(user, "email", "") or "Member"


def _empty_currency_bucket(currency: str) -> dict:
    return {
        "currency": currency,
        "total_expenses": ZERO,
        "total_owed": ZERO,
        "total_owes": ZERO,
        "owed_by": set(),
        "owes_to": set(),
        "group_count": 0,
    }


def _serialize_currency_bucket(bucket: dict) -> dict:
    total_owed = bucket["total_owed"]
    total_owes = bucket["total_owes"]
    net_balance = total_owed - total_owes
    return {
        "currency": bucket["currency"],
        "total_expenses": format_money(bucket["total_expenses"]),
        "totalExpenses": format_money(bucket["total_expenses"]),
        "total_owed": format_money(total_owed),
        "totalOwed": format_money(total_owed),
        "total_owes": format_money(total_owes),
        "totalOwes": format_money(total_owes),
        "net_balance": format_money(net_balance),
        "netBalance": format_money(net_balance),
        "owed_by_count": len(bucket["owed_by"]),
        "owedByCount": len(bucket["owed_by"]),
        "owes_to_count": len(bucket["owes_to"]),
        "owesToCount": len(bucket["owes_to"]),
        "group_count": bucket["group_count"],
        "groupCount": bucket["group_count"],
    }


def build_dashboard_payload(user, request=None) -> dict:
    """Build the complete dashboard response for ``user``."""
    context = {"request": request}

    active_groups = list(
        Group.objects.filter(members__user=user, members__is_active=True)
        .distinct()
        .with_active_members()
        .annotate(expense_count=Count("expenses", distinct=True))
        .select_related("created_by")
        .order_by("-created_at", "-id")
    )

    preferred_currency = get_preferred_currency(user)
    buckets = {}

    group_items = []
    friends_by_id = {}
    for group in active_groups:
        ledger = build_group_ledger(group)
        balance = ledger["balances"].get(user.id, ZERO)
        suggestions = ledger["suggestions"]

        bucket = buckets.setdefault(
            group.currency, _empty_currency_bucket(group.currency)
        )
        bucket["group_count"] += 1
        bucket["total_expenses"] += sum(
            (row["paid"] for row in ledger["rows"]), ZERO
        )
        if balance > ZERO:
            bucket["total_owed"] += balance
        elif balance < ZERO:
            bucket["total_owes"] += -balance
        for suggestion in suggestions:
            if suggestion["to_user_id"] == user.id:
                bucket["owed_by"].add(suggestion["from_user_id"])
            if suggestion["from_user_id"] == user.id:
                bucket["owes_to"].add(suggestion["to_user_id"])

        for membership in get_active_members(group):
            if membership.user_id != user.id and membership.user_id not in friends_by_id:
                friends_by_id[membership.user_id] = membership.user

        group_items.append(
            {
                "group": GroupSerializer(group, context=context).data,
                "type": infer_group_type(group),
                "expenseCount": group.expense_count,
                "expense_count": group.expense_count,
                "balance": format_money(balance),
                "currency": group.currency,
                "is_settled": balance == ZERO,
                "isSettled": balance == ZERO,
            }
        )

    # Summary in the user's preferred currency; other currencies stay separate.
    preferred_bucket = buckets.get(
        preferred_currency, _empty_currency_bucket(preferred_currency)
    )
    total_expenses = preferred_bucket["total_expenses"]
    total_owed = preferred_bucket["total_owed"]
    total_owes = preferred_bucket["total_owes"]
    net_balance = total_owed - total_owes
    total_groups = len(active_groups)

    by_currency = {
        currency: _serialize_currency_bucket(buckets[currency])
        for currency in sorted(buckets)
    }

    summary = {
        "currency": preferred_currency,
        "total_expenses": format_money(total_expenses),
        "totalExpenses": format_money(total_expenses),
        "total_owed": format_money(total_owed),
        "totalOwed": format_money(total_owed),
        "total_owes": format_money(total_owes),
        "totalOwes": format_money(total_owes),
        "net_balance": format_money(net_balance),
        "netBalance": format_money(net_balance),
        "owed_by_count": len(preferred_bucket["owed_by"]),
        "owedByCount": len(preferred_bucket["owed_by"]),
        "owes_to_count": len(preferred_bucket["owes_to"]),
        "owesToCount": len(preferred_bucket["owes_to"]),
        "group_count": total_groups,
        "groupCount": total_groups,
    }

    # Recent expenses (in active groups only, newest first).
    splits_qs = ExpenseSplit.objects.select_related("user").order_by("id")
    recent_expenses = list(
        Expense.objects.filter(
            group__members__user=user, group__members__is_active=True
        )
        .select_related("group", "paid_by", "created_by")
        .prefetch_related(Prefetch("splits", queryset=splits_qs))
        .distinct()
        .order_by("-expense_date", "-created_at", "-id")[:RECENT_ITEMS_LIMIT]
    )
    recent_expenses_data = [
        ExpenseSerializer(expense, context=context).data
        for expense in recent_expenses
    ]
    transactions = [
        {
            "expense": ExpenseSerializer(expense, context=context).data,
            "paidByName": _display_name(expense.paid_by),
            "groupName": expense.group.name,
        }
        for expense in recent_expenses
    ]

    # Recent settlement activity (pending/completed/cancelled all shown as activity;
    # only completed settlements affect balances).
    recent_settlements = list(
        Settlement.objects.filter(
            group__members__user=user, group__members__is_active=True
        )
        .select_related("group", "paid_by", "paid_to")
        .distinct()
        .order_by("-created_at", "-id")[:RECENT_ITEMS_LIMIT]
    )
    recent_settlements_data = SettlementSerializer(
        recent_settlements, many=True, context=context
    ).data

    friends_data = [
        serialize_user(friend, request)
        for friend in friends_by_id.values()
    ]

    recent_groups = group_items[:RECENT_GROUPS_LIMIT]

    return {
        "user": UserSerializer(user, context=context).data,
        # Task-level top fields (all scoped to the authenticated user).
        "totalGroups": total_groups,
        "total_groups": total_groups,
        "recentGroups": recent_groups,
        "recent_groups": recent_groups,
        "totalExpenses": format_money(total_expenses),
        "total_expenses": format_money(total_expenses),
        "totalOwed": format_money(total_owed),
        "total_owed": format_money(total_owed),
        "totalOwes": format_money(total_owes),
        "total_owes": format_money(total_owes),
        "netBalance": format_money(net_balance),
        "net_balance": format_money(net_balance),
        "currency": preferred_currency,
        "byCurrency": by_currency,
        "by_currency": by_currency,
        "recentExpenses": recent_expenses_data,
        "recent_expenses": recent_expenses_data,
        "recentSettlements": recent_settlements_data,
        "recent_settlements": recent_settlements_data,
        # Frontend DashboardData compatible blocks.
        "summary": summary,
        "groups": group_items,
        "transactions": transactions,
        "friends": friends_data,
    }
