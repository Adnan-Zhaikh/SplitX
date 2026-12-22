"""
Settlement engine: balances, transfer simplification, payment recording and
history consistency.

Balance definition (for every member of a group)::

    raw_balance      = total amount paid for expenses - total expense share
    settled_net      = completed settlements sent - completed settlements received
    current_balance  = raw_balance + settled_net

A positive ``current_balance`` means the member should receive money, a
negative balance means they owe money and zero means they are settled.
Pending and cancelled settlements never affect balances; only ``completed``
settlements do.

Suggested transfers are generated with a greedy two-pointer matching in
integer cents (largest debtor -> largest creditor), which produces at most
``n - 1`` transfers for ``n`` members with a non-zero balance.  They are only
suggestions and are never persisted.

All mutations that change what a member owes (recording/completing a
settlement, creating/editing/deleting an expense) run inside a transaction and
serialize on the group row so balances cannot be read/written concurrently.
"""

from decimal import Decimal, InvalidOperation

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException, NotFound, ValidationError

from apps.accounts.models import UserSettings
from apps.expenses.models import Expense, ExpenseSplit
from apps.expenses.services import (
    GroupMembershipRequired,
    from_cents,
    quantize_money,
    require_active_group_member,
    to_cents,
)
from apps.groups.models import Group, GroupMember
from apps.groups.services import (
    get_active_members,
    get_active_membership,
)

from .models import Settlement

User = get_user_model()

ZERO = Decimal("0.00")
MAX_NOTE_LENGTH = 1000
MAX_PAYMENT_METHOD_LENGTH = 50


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------


class SettlementActionForbidden(APIException):
    """Raised when a member is not allowed to complete/cancel/record a payment."""

    status_code = status.HTTP_403_FORBIDDEN
    default_detail = (
        "Only the payer, the receiver, or a group admin can perform this action."
    )
    default_code = "settlement_action_forbidden"


class SettlementConflict(APIException):
    """Raised when an expense change would contradict completed settlements."""

    status_code = status.HTTP_409_CONFLICT
    default_detail = (
        "This change would conflict with the completed settlement history of this "
        "group. It would leave a member who already paid owing money again, or a "
        "member who already received money owing money. Record an adjustment or "
        "keep the payment history consistent."
    )
    default_code = "settlement_history_conflict"


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def _money(value) -> Decimal:
    """Normalise a value to a 2-decimal Decimal."""
    if value is None:
        return ZERO
    try:
        return quantize_money(value)
    except InvalidOperation:
        return ZERO


def _sum_rows(rows, key) -> dict[int, Decimal]:
    totals = {}
    for row in rows:
        totals[row[key]] = _money(row["total"])
    return totals


def _normalize_amount(amount) -> Decimal:
    """Validate a settlement amount: valid money, <= 2 decimals, > 0."""
    try:
        raw = amount if isinstance(amount, Decimal) else Decimal(str(amount))
    except (InvalidOperation, TypeError, ValueError):
        raise ValidationError({"amount": ["Enter a valid monetary amount."]}) from None
    if not raw.is_finite():
        raise ValidationError({"amount": ["Enter a valid monetary amount."]})
    normalized = quantize_money(raw)
    if raw != normalized:
        raise ValidationError({"amount": ["Amounts can have at most 2 decimal places."]})
    if normalized <= ZERO:
        raise ValidationError({"amount": ["Amount must be greater than zero."]})
    return normalized


def _resolve_currency(group, currency) -> str:
    resolved = (currency or group.currency or UserSettings.Currency.USD)
    if isinstance(resolved, str):
        resolved = resolved.strip().upper()
    if resolved not in UserSettings.Currency.values:
        raise ValidationError({"currency": ["Unsupported currency."]})
    if resolved != group.currency:
        raise ValidationError(
            {
                "currency": [
                    f"Settlement currency must match the group currency ({group.currency})."
                ]
            }
        )
    return resolved


def _ensure_amount_within_outstanding(amount, outstanding, currency) -> None:
    if outstanding <= ZERO:
        raise ValidationError(
            {
                "amount": [
                    "There is no outstanding debt between these members in this group."
                ]
            }
        )
    if amount > outstanding:
        raise ValidationError(
            {
                "amount": [
                    f"Amount exceeds the outstanding debt of {outstanding:.2f} "
                    f"{currency} between these members."
                ]
            }
        )


def _can_manage_settlement(settlement, user, membership) -> bool:
    if membership is None:
        return False
    if membership.role == GroupMember.Role.ADMIN:
        return True
    return user.id in (settlement.paid_by_id, settlement.paid_to_id)


# ---------------------------------------------------------------------------
# Pure balance / simplification helpers
# ---------------------------------------------------------------------------


def simplify_balances(balances) -> list[dict]:
    """Turn net balances into a minimal list of suggested transfers.

    ``balances`` maps ``user_id -> signed Decimal`` (positive = should receive,
    negative = owes).  The algorithm repeatedly matches the largest debtor with
    the largest creditor; every transfer clears at least one member, so there
    are at most ``n - 1`` suggestions for ``n`` non-zero members.

    Returns rows of ``{"from_user_id", "to_user_id", "amount"}`` where
    ``amount`` is a 2-decimal ``Decimal``.
    """
    debtors = []
    creditors = []
    for user_id, balance in balances.items():
        cents = to_cents(_money(balance))
        if cents < 0:
            debtors.append([int(user_id), -cents])
        elif cents > 0:
            creditors.append([int(user_id), cents])

    # Deterministic ordering: largest amounts first, then lowest user id.
    debtors.sort(key=lambda item: (-item[1], item[0]))
    creditors.sort(key=lambda item: (-item[1], item[0]))

    transfers = []
    debtor_index = 0
    creditor_index = 0
    while debtor_index < len(debtors) and creditor_index < len(creditors):
        debtor_id, debt = debtors[debtor_index]
        creditor_id, credit = creditors[creditor_index]
        amount = min(debt, credit)
        if amount > 0:
            transfers.append(
                {
                    "from_user_id": debtor_id,
                    "to_user_id": creditor_id,
                    "amount": from_cents(amount),
                }
            )
        debtors[debtor_index][1] -= amount
        creditors[creditor_index][1] -= amount
        if debtors[debtor_index][1] == 0:
            debtor_index += 1
        if creditors[creditor_index][1] == 0:
            creditor_index += 1
    return transfers


def get_outstanding_between(balances, payer_id, payee_id) -> Decimal:
    """Maximum amount ``payer_id`` can still pay ``payee_id``.

    A recorded payment is valid while the payer is still a net debtor and the
    receiver is still a net creditor.  The outstanding amount is the smaller of
    the payer's remaining deficit and the receiver's remaining credit, so a
    payment can never push either member past zero.
    """
    payer_balance = _money(balances.get(payer_id, ZERO))
    payee_balance = _money(balances.get(payee_id, ZERO))
    if payer_balance >= ZERO or payee_balance <= ZERO:
        return ZERO
    return min(-payer_balance, payee_balance)


# ---------------------------------------------------------------------------
# Ledger / balances
# ---------------------------------------------------------------------------


def build_group_ledger(group) -> dict:
    """Compute the full balance ledger and suggestions for one group.

    The ledger includes every active member (even when settled) and any former
    member who still has a non-zero balance, paid, share or settlement history.
    """
    expenses = Expense.objects.filter(group=group)
    splits = ExpenseSplit.objects.filter(expense__group=group)
    completed = Settlement.objects.filter(
        group=group, status=Settlement.Status.COMPLETED
    )

    paid = _sum_rows(
        expenses.values("paid_by_id").annotate(total=Sum("amount")),
        "paid_by_id",
    )
    share = _sum_rows(
        splits.values("user_id").annotate(total=Sum("share_amount")),
        "user_id",
    )
    sent = _sum_rows(
        completed.values("paid_by_id").annotate(total=Sum("amount")),
        "paid_by_id",
    )
    received = _sum_rows(
        completed.values("paid_to_id").annotate(total=Sum("amount")),
        "paid_to_id",
    )

    active_memberships = get_active_members(group)
    ordered_ids = [membership.user_id for membership in active_memberships]
    active_ids = set(ordered_ids)
    involved_ids = set(paid) | set(share) | set(sent) | set(received)
    for user_id in sorted(involved_ids):
        if user_id not in active_ids:
            ordered_ids.append(user_id)

    users = {membership.user_id: membership.user for membership in active_memberships}
    missing_ids = [user_id for user_id in ordered_ids if user_id not in users]
    if missing_ids:
        users.update(User.objects.in_bulk(missing_ids))

    rows = []
    balances = {}
    for user_id in ordered_ids:
        paid_amount = _money(paid.get(user_id, ZERO))
        share_amount = _money(share.get(user_id, ZERO))
        sent_amount = _money(sent.get(user_id, ZERO))
        received_amount = _money(received.get(user_id, ZERO))
        raw_balance = paid_amount - share_amount
        balance = raw_balance + sent_amount - received_amount
        raw_balance = from_cents(to_cents(raw_balance))
        balance = from_cents(to_cents(balance))
        if balance > ZERO:
            direction = "receives"
        elif balance < ZERO:
            direction = "owes"
        else:
            direction = "settled"
        rows.append(
            {
                "user": users[user_id],
                "user_id": user_id,
                "paid": paid_amount,
                "share": share_amount,
                "settled_paid": sent_amount,
                "settled_received": received_amount,
                "raw_balance": raw_balance,
                "balance": balance,
                "status": direction,
                "is_active_member": user_id in active_ids,
            }
        )
        balances[user_id] = balance

    suggestions = simplify_balances(balances)
    for suggestion in suggestions:
        suggestion["currency"] = group.currency

    return {
        "group": group,
        "currency": group.currency,
        "rows": rows,
        "balances": balances,
        "suggestions": suggestions,
        "is_settled": all(balance == ZERO for balance in balances.values()),
    }


def calculate_member_balances(group) -> dict[int, Decimal]:
    """Return ``{user_id: current_balance}`` for every member of ``group``."""
    return build_group_ledger(group)["balances"]


# ---------------------------------------------------------------------------
# Shared lookups
# ---------------------------------------------------------------------------


def get_user_active_groups(user) -> list[Group]:
    """Groups where ``user`` has an active membership, newest first."""
    if not (user and getattr(user, "is_authenticated", False)):
        return []
    return list(
        Group.objects.filter(
            members__user=user, members__is_active=True
        )
        .distinct()
        .order_by("-created_at", "-id")
    )


def get_preferred_currency(user) -> str:
    currency = (
        UserSettings.objects.filter(user=user)
        .values_list("currency", flat=True)
        .first()
    )
    return currency or UserSettings.Currency.USD


def get_settlement_for_user(user, pk) -> Settlement:
    """Return a settlement visible to ``user`` or raise ``NotFound`` (404).

    Only settlements of groups where the caller has an active membership are
    visible; non-members and removed members cannot distinguish a missing
    settlement from one that exists in another group.
    """
    if not (user and getattr(user, "is_authenticated", False)):
        raise NotFound("Settlement not found.")
    settlement = (
        Settlement.objects.filter(
            pk=pk,
            group__members__user=user,
            group__members__is_active=True,
        )
        .select_related("group", "paid_by", "paid_to")
        .distinct()
        .first()
    )
    if settlement is None:
        raise NotFound("Settlement not found.")
    return settlement


# ---------------------------------------------------------------------------
# Recording / completing / cancelling settlements
# ---------------------------------------------------------------------------


def record_settlement(*, user, data) -> Settlement:
    """Record a settlement payment inside a transaction.

    Workflow rules:

    * The caller must be an active member of the group (403 otherwise).
    * Payer and receiver must both be active members of the same group and be
      different users.
    * The currency must match the group currency; the amount must be positive
      with at most 2 decimals and must not exceed the outstanding debt between
      the two members (based on completed settlements only).
    * If the caller is the payer, the settlement is ``completed`` by default
      (the payer recording their own payment is treated as verification).
      Otherwise it is created ``pending`` until the payer, receiver, or a group
      admin completes it via the completion endpoint.
    * Only the payer, receiver, or a group admin may explicitly record a
      settlement directly as ``completed``.
    """
    group = data["group"]
    membership = get_active_membership(group, user)
    if membership is None:
        raise GroupMembershipRequired()

    paid_by = data.get("paid_by") or user
    paid_to = data["paid_to"]

    if paid_by.pk == paid_to.pk:
        raise ValidationError(
            {"paid_to": ["Payer and receiver must be different users."]}
        )
    require_active_group_member(group, paid_by, field="paid_by")
    require_active_group_member(group, paid_to, field="paid_to")

    currency = _resolve_currency(group, data.get("currency"))
    amount = _normalize_amount(data["amount"])

    payment_method = (data.get("payment_method") or "").strip()
    if len(payment_method) > MAX_PAYMENT_METHOD_LENGTH:
        raise ValidationError(
            {
                "payment_method": [
                    f"Payment method must be at most {MAX_PAYMENT_METHOD_LENGTH} characters."
                ]
            }
        )
    note = (data.get("note") or "").strip()
    if len(note) > MAX_NOTE_LENGTH:
        raise ValidationError(
            {"note": [f"Note must be at most {MAX_NOTE_LENGTH} characters."]}
        )

    requested_status = data.get("status")
    if isinstance(requested_status, str):
        requested_status = requested_status.strip().lower() or None
    else:
        requested_status = None
    if requested_status and requested_status not in (
        Settlement.Status.PENDING,
        Settlement.Status.COMPLETED,
    ):
        raise ValidationError(
            {
                "status": [
                    "Status must be either 'pending' or 'completed'. Use the cancel endpoint to cancel."
                ]
            }
        )
    default_status = (
        Settlement.Status.COMPLETED
        if paid_by.pk == user.pk
        else Settlement.Status.PENDING
    )
    target_status = requested_status or default_status

    if target_status == Settlement.Status.COMPLETED:
        allowed_to_complete = (
            paid_by.pk == user.pk
            or paid_to.pk == user.pk
            or membership.role == GroupMember.Role.ADMIN
        )
        if not allowed_to_complete:
            raise SettlementActionForbidden(
                "Only the payer, the receiver, or a group admin can mark a "
                "settlement as completed."
            )

    with transaction.atomic():
        # Serialize balance checks and writes for this group.
        Group.objects.select_for_update().get(pk=group.pk)
        ledger = build_group_ledger(group)
        outstanding = get_outstanding_between(
            ledger["balances"], paid_by.pk, paid_to.pk
        )
        _ensure_amount_within_outstanding(amount, outstanding, currency)

        paid_at = None
        if target_status == Settlement.Status.COMPLETED:
            paid_at = data.get("paid_at") or timezone.now()

        settlement = Settlement.objects.create(
            group=group,
            paid_by=paid_by,
            paid_to=paid_to,
            amount=amount,
            currency=currency,
            status=target_status,
            payment_method=payment_method,
            note=note,
            paid_at=paid_at,
        )
    return settlement


def complete_settlement(*, user, settlement) -> Settlement:
    """Mark a pending settlement as completed through the authorized workflow.

    Allowed for the payer, the receiver, or an active group admin.  The amount
    is re-checked against the current outstanding debt inside a transaction so
    a stale pending settlement can never overpay after other payments or
    expense edits.
    """
    with transaction.atomic():
        group = Group.objects.select_for_update().get(pk=settlement.group_id)
        locked = (
            Settlement.objects.select_for_update(of=("self",))
            .select_related("group", "paid_by", "paid_to")
            .get(pk=settlement.pk)
        )
        membership = get_active_membership(group, user)
        if membership is None:
            raise NotFound("Settlement not found.")
        if not _can_manage_settlement(locked, user, membership):
            raise SettlementActionForbidden()

        if locked.status == Settlement.Status.COMPLETED:
            raise ValidationError(
                {"status": ["This settlement is already completed."]}
            )
        if locked.status == Settlement.Status.CANCELLED:
            raise ValidationError(
                {"status": ["Cancelled settlements cannot be completed."]}
            )

        if locked.currency != group.currency:
            raise ValidationError(
                {
                    "currency": [
                        f"Settlement currency must match the group currency ({group.currency})."
                    ]
                }
            )
        ledger = build_group_ledger(group)
        outstanding = get_outstanding_between(
            ledger["balances"], locked.paid_by_id, locked.paid_to_id
        )
        _ensure_amount_within_outstanding(
            _money(locked.amount), outstanding, locked.currency
        )

        locked.status = Settlement.Status.COMPLETED
        locked.paid_at = timezone.now()
        locked.save(update_fields=["status", "paid_at", "updated_at"])
    return locked


def cancel_settlement(*, user, settlement) -> Settlement:
    """Cancel a pending settlement.  Completed settlements cannot be cancelled."""
    with transaction.atomic():
        group = Group.objects.select_for_update().get(pk=settlement.group_id)
        locked = (
            Settlement.objects.select_for_update(of=("self",))
            .select_related("group", "paid_by", "paid_to")
            .get(pk=settlement.pk)
        )
        membership = get_active_membership(group, user)
        if membership is None:
            raise NotFound("Settlement not found.")
        if not _can_manage_settlement(locked, user, membership):
            raise SettlementActionForbidden()

        if locked.status == Settlement.Status.COMPLETED:
            raise ValidationError(
                {"status": ["Completed settlements cannot be cancelled."]}
            )
        if locked.status == Settlement.Status.CANCELLED:
            raise ValidationError(
                {"status": ["This settlement is already cancelled."]}
            )

        locked.status = Settlement.Status.CANCELLED
        locked.save(update_fields=["status", "updated_at"])
    return locked


# ---------------------------------------------------------------------------
# History consistency guard (used by the expenses app)
# ---------------------------------------------------------------------------


def ensure_settlements_consistent(group) -> None:
    """Reject expense changes that make completed settlements impossible.

    Balances are always derived live from the current expenses minus completed
    settlements.  A completed payment history stays valid as long as no member
    is pushed past zero by it:

    * a member who was a net debtor (raw balance < 0) must not end up a net
      creditor after completed settlements;
    * a member who was a net creditor (raw balance > 0) must not end up owing;
    * a member whose raw balance is zero must stay at zero after settlements.

    Raises ``SettlementConflict`` (409) when an expense create/update/delete
    would break the invariant; callers run inside ``transaction.atomic()`` so
    the expense change rolls back.  Existing settlement records are never
    silently modified or deleted.
    """
    if not Settlement.objects.filter(
        group=group, status=Settlement.Status.COMPLETED
    ).exists():
        return

    ledger = build_group_ledger(group)
    for row in ledger["rows"]:
        raw = row["raw_balance"]
        final = row["balance"]
        inconsistent = (
            (raw > ZERO and final < ZERO)
            or (raw < ZERO and final > ZERO)
            or (raw == ZERO and final != ZERO)
        )
        if inconsistent:
            raise SettlementConflict()


# ---------------------------------------------------------------------------
# Summary helpers
# ---------------------------------------------------------------------------


def _empty_totals() -> dict:
    return {
        "total_expenses": ZERO,
        "total_owed": ZERO,
        "total_owes": ZERO,
        "owed_by": set(),
        "owes_to": set(),
        "group_count": 0,
    }


def _add_group_to_totals(totals: dict, ledger: dict, user_id: int) -> None:
    balance = ledger["balances"].get(user_id, ZERO)
    totals["group_count"] += 1
    # Sum of all paid amounts in this group (each expense counted once)
    group_expenses_total = sum((row["paid"] for row in ledger["rows"]), ZERO)
    totals["total_expenses"] += group_expenses_total
    if balance > ZERO:
        totals["total_owed"] += balance
    elif balance < ZERO:
        totals["total_owes"] += -balance
    for suggestion in ledger["suggestions"]:
        if suggestion["to_user_id"] == user_id:
            totals["owed_by"].add(suggestion["from_user_id"])
        if suggestion["from_user_id"] == user_id:
            totals["owes_to"].add(suggestion["to_user_id"])


def compute_summary(user, group=None) -> dict:
    """Compute the caller's balance summary for one group or all their groups.

    Without ``group`` the top-level totals are expressed in the user's preferred
    currency (from settings) and include only groups using that currency, so
    different currencies are never added together.  ``by_currency`` carries the
    same breakdown for every currency the user has active groups in.
    """
    if group is not None:
        ledger = build_group_ledger(group)
        totals = _empty_totals()
        _add_group_to_totals(totals, ledger, user.id)
        return {
            "group": group,
            "currency": group.currency,
            "totals": totals,
            "by_currency": None,
            "total_groups": 1,
            "currency_group_count": 1,
        }

    groups = get_user_active_groups(user)
    buckets: dict[str, dict] = {}
    for active_group in groups:
        ledger = build_group_ledger(active_group)
        bucket = buckets.setdefault(active_group.currency, _empty_totals())
        _add_group_to_totals(bucket, ledger, user.id)

    preferred = get_preferred_currency(user)
    totals = buckets.get(preferred, _empty_totals())
    return {
        "group": None,
        "currency": preferred,
        "totals": totals,
        "by_currency": buckets,
        "total_groups": len(groups),
        "currency_group_count": totals["group_count"],
    }
