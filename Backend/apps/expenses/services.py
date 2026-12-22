"""
Business logic for expense management and splitting.

All monetary arithmetic uses ``Decimal`` and is rounded to the smallest unit
(``0.01``) via integer cents, so the sum of the shares always equals the
expense total:

* **equal**      - total is divided into cents; any leftover cents are handed
                   out one each to the first participants (in input order).
* **exact** /    - callers supply each member's amount; the amounts must be
  **unequal**     non-negative, have at most 2 decimal places and add up to
                   the total exactly.
* **percentage** - callers supply percentages that add up to 100; each share
                   is computed with the largest-remainder method so rounding
                   never loses or invents a cent.

The calculation helpers (``calculate_equal_split``, ``calculate_exact_split``,
``calculate_percentage_split``, ``calculate_splits``) are pure functions and can
be reused by future settlement/balance code.
"""

from decimal import Decimal, InvalidOperation, ROUND_FLOOR, ROUND_HALF_UP

from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError

from apps.accounts.models import UserSettings
from apps.groups.models import GroupMember
from apps.groups.services import get_active_membership

from .models import Expense, ExpenseSplit, SplitType


# ---------------------------------------------------------------------------
# Constants and errors
# ---------------------------------------------------------------------------

MONEY_QUANTUM = Decimal("0.01")
PERCENT_QUANTUM = Decimal("0.0001")
HUNDRED = Decimal("100")
ZERO = Decimal("0")
SPLIT_TYPES = tuple(SplitType.values)


class GroupMembershipRequired(APIException):
    """Raised when a non-member tries to work with a group's expenses."""

    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "You must be an active member of this group to perform this action."
    default_code = "group_membership_required"


class ExpenseEditForbidden(APIException):
    """Raised when a member without edit rights tries to change an expense."""

    status_code = status.HTTP_403_FORBIDDEN
    default_detail = (
        "Only the expense creator, the payer, or a group admin can modify this expense."
    )
    default_code = "expense_edit_forbidden"


# ---------------------------------------------------------------------------
# Decimal helpers
# ---------------------------------------------------------------------------


def _split_error(message: str) -> ValidationError:
    return ValidationError({"splits": [message]})


def quantize_money(value) -> Decimal:
    """Convert ``value`` to a Decimal with exactly 2 decimal places (half-up)."""
    if isinstance(value, bool):
        raise InvalidOperation("Boolean is not a valid amount")
    try:
        decimal_value = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise InvalidOperation(f"Invalid amount: {value!r}") from None
    if not decimal_value.is_finite():
        raise InvalidOperation(f"Invalid amount: {value!r}")
    return decimal_value.quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)


def quantize_percentage(value) -> Decimal:
    """Convert ``value`` to a Decimal with at most 4 decimal places."""
    if isinstance(value, bool):
        raise InvalidOperation("Boolean is not a valid percentage")
    try:
        decimal_value = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise InvalidOperation(f"Invalid percentage: {value!r}") from None
    if not decimal_value.is_finite():
        raise InvalidOperation(f"Invalid percentage: {value!r}")
    return decimal_value.quantize(PERCENT_QUANTUM, rounding=ROUND_HALF_UP)


def to_cents(amount: Decimal) -> int:
    """Return the amount as an integer number of cents (smallest unit)."""
    return int(quantize_money(amount) * 100)


def from_cents(cents: int) -> Decimal:
    """Convert an integer number of cents back to a 2-decimal Decimal."""
    return (Decimal(int(cents)) / Decimal(100)).quantize(MONEY_QUANTUM)


def _normalize_total(total) -> Decimal:
    """Validate that an expense total is a positive amount with <= 2 decimals."""
    try:
        normalized = quantize_money(total)
    except InvalidOperation:
        raise ValidationError({"amount": ["Enter a valid monetary amount."]}) from None
    if normalized != _as_decimal_or_none(total):
        raise ValidationError({"amount": ["Amounts can have at most 2 decimal places."]})
    if normalized <= ZERO:
        raise ValidationError({"amount": ["Amount must be greater than zero."]})
    return normalized


def _as_decimal_or_none(value):
    try:
        if isinstance(value, bool):
            return None
        decimal_value = value if isinstance(value, Decimal) else Decimal(str(value))
        return decimal_value if decimal_value.is_finite() else None
    except (InvalidOperation, TypeError, ValueError):
        return None


def _parse_user_id(value) -> int:
    if isinstance(value, bool) or value is None:
        raise _split_error("Each split must include a valid member id.")
    try:
        user_id = int(value)
    except (TypeError, ValueError):
        raise _split_error("Each split must include a valid member id.") from None
    if user_id <= 0:
        raise _split_error("Each split must include a valid member id.")
    return user_id


def _entry_user_id(entry) -> int:
    if isinstance(entry, dict):
        return _parse_user_id(entry.get("user_id"))
    return _parse_user_id(entry)


def _extract_entries(entries) -> list[dict]:
    """Normalise a split payload to a list of dicts with a valid ``user_id``."""
    if not isinstance(entries, (list, tuple)) or len(entries) == 0:
        raise _split_error("At least one split is required.")
    normalized = []
    for entry in entries:
        if isinstance(entry, dict):
            normalized.append(dict(entry))
        else:
            normalized.append({"user_id": entry})
    return normalized


def _parse_entry_decimal(entry: dict, key: str, *, label: str, quantizer, max_places: int):
    article = "an" if label[:1].lower() in "aeiou" else "a"
    raw = entry.get(key)
    if raw is None or raw == "":
        raise _split_error(f"Each split must include {article} {label}.")
    try:
        decimal_value = quantizer(raw)
    except InvalidOperation:
        raise _split_error(f"Each split must include a valid {label}.") from None
    raw_decimal = _as_decimal_or_none(raw)
    if raw_decimal is None or decimal_value != raw_decimal:
        raise _split_error(f"Each {label} can have at most {max_places} decimal places.")
    return decimal_value


def _ensure_unique_users(user_ids) -> None:
    if len(set(user_ids)) != len(user_ids):
        raise _split_error("Each member can appear only once in splits.")


# ---------------------------------------------------------------------------
# Pure split calculations
# ---------------------------------------------------------------------------


def calculate_equal_split(total, user_ids) -> list[dict]:
    """Divide ``total`` equally among ``user_ids``, distributing leftover cents.

    Example: ``10.00`` among 3 people -> ``3.34, 3.33, 3.33``.
    The extra cents go to the first participants in the order supplied.
    """
    total = _normalize_total(total)
    if not isinstance(user_ids, (list, tuple)) or len(user_ids) == 0:
        raise _split_error("At least one split is required.")
    ids = [_entry_user_id(uid) for uid in user_ids]
    _ensure_unique_users(ids)

    total_cents = to_cents(total)
    base_cents, remainder = divmod(total_cents, len(ids))
    shares = []
    for index, user_id in enumerate(ids):
        cents = base_cents + (1 if index < remainder else 0)
        shares.append(
            {
                "user_id": user_id,
                "share_amount": from_cents(cents),
                "percentage": None,
            }
        )
    return shares


def calculate_exact_split(total, entries) -> list[dict]:
    """Validate per-member amounts (also used for ``unequal`` splits)."""
    total = _normalize_total(total)
    rows = _extract_entries(entries)
    users = []
    shares = []
    for row in rows:
        user_id = _parse_user_id(row.get("user_id"))
        amount = _parse_entry_decimal(
            row, "amount", label="amount", quantizer=quantize_money, max_places=2
        )
        if amount < ZERO:
            raise _split_error("Share amounts cannot be negative.")
        users.append(user_id)
        shares.append(amount)
    _ensure_unique_users(users)

    total_cents = to_cents(total)
    share_cents = [to_cents(share) for share in shares]
    if sum(share_cents) != total_cents:
        total_str = f"{total:.2f}"
        share_str = f"{from_cents(sum(share_cents)):.2f}"
        raise _split_error(
            f"Sum of shares ({share_str}) must equal the expense amount ({total_str})."
        )
    return [
        {"user_id": user_id, "share_amount": share, "percentage": None}
        for user_id, share in zip(users, shares)
    ]


def calculate_unequal_split(total, entries) -> list[dict]:
    """Alias of ``calculate_exact_split`` for explicitly unequal amounts."""
    return calculate_exact_split(total, entries)


def calculate_percentage_split(total, entries) -> list[dict]:
    """Compute shares from percentages that must add up to exactly 100.

    Uses the largest-remainder method in integer cents so the resulting shares
    always sum to the expense total.
    """
    total = _normalize_total(total)
    rows = _extract_entries(entries)

    users = []
    percentages = []
    for row in rows:
        user_id = _parse_user_id(row.get("user_id"))
        percentage = _parse_entry_decimal(
            row,
            "percentage",
            label="percentage",
            quantizer=quantize_percentage,
            max_places=4,
        )
        if percentage < ZERO or percentage > HUNDRED:
            raise _split_error("Percentages must be between 0 and 100.")
        users.append(user_id)
        percentages.append(percentage)
    _ensure_unique_users(users)

    percentage_sum = sum(percentages, ZERO)
    if percentage_sum != HUNDRED:
        got = format(percentage_sum.normalize(), "f")
        raise _split_error(f"Sum of percentages must equal 100 (got {got}).")

    total_cents = to_cents(total)
    raw_shares = [Decimal(total_cents) * pct / HUNDRED for pct in percentages]
    base_cents = [
        int(raw.to_integral_value(rounding=ROUND_FLOOR)) for raw in raw_shares
    ]
    remainders = [raw - Decimal(base) for raw, base in zip(raw_shares, base_cents)]
    leftover = total_cents - sum(base_cents)

    if leftover < 0:
        # Defensive: cannot happen because the floors never exceed the raw sums.
        leftover = 0
    order = sorted(
        range(len(rows)), key=lambda i: (-remainders[i], i)
    )
    for index in order[:leftover]:
        base_cents[index] += 1

    return [
        {
            "user_id": user_id,
            "share_amount": from_cents(cents),
            "percentage": pct,
        }
        for user_id, cents, pct in zip(users, base_cents, percentages)
    ]


def calculate_splits(total, split_type, entries) -> list[dict]:
    """Dispatch to the right split calculator and return normalised rows.

    Each returned row is ``{"user_id": int, "share_amount": Decimal,
    "percentage": Decimal | None}``.
    """
    total = _normalize_total(total)
    if not isinstance(split_type, str):
        raise ValidationError({"split_type": ["Unsupported split type."]})
    split_type = split_type.strip().lower()
    if split_type not in SPLIT_TYPES:
        raise ValidationError(
            {
                "split_type": [
                    f"Unsupported split type. Choose one of: {', '.join(SPLIT_TYPES)}."
                ]
            }
        )
    rows = _extract_entries(entries)

    if split_type == SplitType.EQUAL:
        user_ids = [_entry_user_id(row) for row in rows]
        return calculate_equal_split(total, user_ids)
    if split_type == SplitType.PERCENTAGE:
        return calculate_percentage_split(total, rows)
    if split_type == SplitType.UNEQUAL:
        return calculate_unequal_split(total, rows)
    return calculate_exact_split(total, rows)


# ---------------------------------------------------------------------------
# Membership / field validation helpers
# ---------------------------------------------------------------------------


def require_active_group_member(group, user, *, field="paid_by", message=None):
    """Ensure ``user`` is an active member of ``group`` or raise a 400 error."""
    membership = get_active_membership(group, user)
    if membership is None:
        raise ValidationError(
            {
                field: [
                    message
                    or "The selected user is not an active member of this group."
                ]
            }
        )
    return membership


def _validate_expense_group_membership(group, user):
    membership = get_active_membership(group, user)
    if membership is None:
        raise GroupMembershipRequired()
    return membership


def _clean_title(value) -> str:
    title = (value or "").strip()
    if not title:
        raise ValidationError({"title": ["Title cannot be blank."]})
    if len(title) > 200:
        raise ValidationError({"title": ["Title must be at most 200 characters."]})
    return title


def _clean_description(value) -> str:
    return (value or "").strip()


def _clean_category(value) -> str:
    category = (value or "").strip().lower()
    if len(category) > 50:
        raise ValidationError({"category": ["Category must be at most 50 characters."]})
    return category


def _resolve_currency(group, currency) -> str:
    resolved = (currency or group.currency or UserSettings.Currency.USD).strip().upper()
    if resolved not in UserSettings.Currency.values:
        raise ValidationError({"currency": ["Unsupported currency."]})
    if resolved != group.currency:
        raise ValidationError(
            {
                "currency": [
                    f"Expense currency must match the group currency ({group.currency})."
                ]
            }
        )
    return resolved


def validate_receipt_for_expense(receipt, group) -> None:
    """A linked receipt must belong to the group and be confirmed by a user."""
    if receipt.group_id != group.id:
        raise ValidationError({"receipt": ["Receipt does not belong to this group."]})
    if not receipt.is_confirmed:
        raise ValidationError(
            {
                "receipt": [
                    "Review and confirm the receipt before attaching it to an expense."
                ]
            }
        )


def build_splits(*, group, total, split_type, entries) -> list[dict]:
    """Calculate splits and verify every member is an active group member."""
    calculated = calculate_splits(total, split_type, entries)
    user_ids = [row["user_id"] for row in calculated]
    active_ids = set(
        GroupMember.objects.filter(
            group=group, user_id__in=user_ids, is_active=True
        ).values_list("user_id", flat=True)
    )
    missing = [uid for uid in user_ids if uid not in active_ids]
    if missing:
        listed = ", ".join(str(uid) for uid in missing)
        raise _split_error(
            f"Users {listed} are not active members of this group."
        )
    return calculated


# ---------------------------------------------------------------------------
# Permissions
# ---------------------------------------------------------------------------


def can_modify_expense(expense, user, membership=None) -> bool:
    """Creator, payer, or an active group admin may edit/delete an expense."""
    if not (user and getattr(user, "is_authenticated", False)):
        return False
    if membership is None:
        membership = get_active_membership(expense.group, user)
    if membership is None:
        return False
    if membership.role == GroupMember.Role.ADMIN:
        return True
    return expense.created_by_id == user.id or expense.paid_by_id == user.id


# ---------------------------------------------------------------------------
# Expense CRUD
# ---------------------------------------------------------------------------


def _create_split_rows(expense, calculated, split_type: str) -> None:
    for row in calculated:
        ExpenseSplit.objects.create(
            expense=expense,
            user_id=row["user_id"],
            share_amount=row["share_amount"],
            split_type=split_type,
            percentage=row.get("percentage"),
        )


def create_expense(*, user, data) -> Expense:
    """Create an expense and its splits atomically.

    ``data`` is the validated payload of ``ExpenseWriteSerializer``.  Membership
    of the caller, payer and every split member is checked here so business
    rules hold no matter who calls the service.
    """
    group = data["group"]
    _validate_expense_group_membership(group, user)

    title = _clean_title(data.get("title"))
    amount = _normalize_total(data.get("amount"))
    currency = _resolve_currency(group, data.get("currency"))
    paid_by = data.get("paid_by") or user
    require_active_group_member(group, paid_by, field="paid_by")

    receipt = data.get("receipt")
    if receipt is not None:
        validate_receipt_for_expense(receipt, group)

    split_type = data.get("split_type") or SplitType.EQUAL
    if isinstance(split_type, str):
        split_type = split_type.strip().lower()
    calculated = build_splits(
        group=group,
        total=amount,
        split_type=split_type,
        entries=data.get("splits"),
    )
    description = _clean_description(data.get("description"))
    category = _clean_category(data.get("category"))
    expense_date = data.get("expense_date") or timezone.localdate()

    with transaction.atomic():
        expense = Expense.objects.create(
            group=group,
            title=title,
            description=description,
            amount=amount,
            currency=currency,
            paid_by=paid_by,
            created_by=user,
            category=category,
            expense_date=expense_date,
            receipt=receipt,
        )
        _create_split_rows(expense, calculated, split_type)
        # A new expense must not leave completed settlement payments
        # over-settled (e.g. a member who already received money becoming a
        # debtor again).  Raises SettlementConflict (409) and rolls back.
        from apps.settlements.services import ensure_settlements_consistent

        ensure_settlements_consistent(group)
    return expense


def update_expense(*, expense, data, user) -> Expense:
    """Partially update an expense and rebuild splits when needed.

    * Changing ``amount`` for equal or percentage splits recalculates the
      shares automatically (percentages are reused for percentage splits).
    * Changing ``amount`` for exact/unequal splits requires new ``splits`` (the
      existing amounts would no longer add up to the new total).
    * Changing ``split_type`` without ``splits`` is only possible when the
      existing shares can be reused (e.g. equal, or exact <-> unequal).
    """
    with transaction.atomic():
        # ``of=("self",)`` locks only the expense row.  Without it PostgreSQL
        # rejects the query ("FOR UPDATE cannot be applied to the nullable side
        # of an outer join") because ``receipt`` is a nullable foreign key, which
        # made every expense edit fail with a 500.
        locked = (
            Expense.objects.select_for_update(of=("self",))
            .select_related("group", "paid_by", "receipt", "created_by")
            .get(pk=expense.pk)
        )
        group = locked.group
        membership = _validate_expense_group_membership(group, user)
        if not can_modify_expense(locked, user, membership=membership):
            raise ExpenseEditForbidden()

        # --- scalar fields -------------------------------------------------
        if "title" in data:
            locked.title = _clean_title(data.get("title"))
        if "description" in data:
            locked.description = _clean_description(data.get("description"))
        if "category" in data:
            locked.category = _clean_category(data.get("category"))
        if "expense_date" in data:
            locked.expense_date = data["expense_date"] or timezone.localdate()
        if data.get("currency"):
            locked.currency = _resolve_currency(group, data["currency"])

        if data.get("paid_by") is not None:
            require_active_group_member(group, data["paid_by"], field="paid_by")
            locked.paid_by = data["paid_by"]

        if "receipt" in data:
            new_receipt = data.get("receipt")
            if new_receipt is not None:
                validate_receipt_for_expense(new_receipt, group)
            locked.receipt = new_receipt

        new_amount = locked.amount
        if "amount" in data:
            new_amount = _normalize_total(data.get("amount"))

        # --- splits --------------------------------------------------------
        existing_splits = list(locked.splits.select_related("user").order_by("id"))
        current_type = (
            existing_splits[0].split_type if existing_splits else SplitType.EQUAL
        )
        new_type = data.get("split_type") or current_type
        if isinstance(new_type, str):
            new_type = new_type.strip().lower()

        amount_changed = new_amount != locked.amount
        type_changed = new_type != current_type
        splits_input = data.get("splits")

        calculated = None
        if splits_input is not None or amount_changed or type_changed:
            if not existing_splits and splits_input is None:
                raise _split_error(
                    "Provide updated splits when changing the amount or split type."
                )
            entries = splits_input
            if entries is None:
                if new_type == SplitType.EQUAL:
                    entries = [{"user_id": s.user_id} for s in existing_splits]
                elif new_type == SplitType.PERCENTAGE and current_type == SplitType.PERCENTAGE and all(
                    s.percentage is not None for s in existing_splits
                ):
                    entries = [
                        {"user_id": s.user_id, "percentage": s.percentage}
                        for s in existing_splits
                    ]
                elif (
                    new_type in (SplitType.EXACT, SplitType.UNEQUAL)
                    and current_type in (SplitType.EXACT, SplitType.UNEQUAL)
                    and not amount_changed
                ):
                    entries = [
                        {"user_id": s.user_id, "amount": s.share_amount}
                        for s in existing_splits
                    ]
                else:
                    raise _split_error(
                        "Provide updated splits when changing the amount or split type."
                    )
            calculated = build_splits(
                group=group,
                total=new_amount,
                split_type=new_type,
                entries=entries,
            )

        locked.amount = new_amount
        locked.save()

        if calculated is not None:
            locked.splits.all().delete()
            _create_split_rows(locked, calculated, new_type)
        # Editing an expense recalculates balances live; reject changes that
        # would contradict completed settlements (rolls back the transaction).
        from apps.settlements.services import ensure_settlements_consistent

        ensure_settlements_consistent(group)
    return locked


def delete_expense(*, expense, user) -> None:
    """Delete an expense (and its splits) if ``user`` is allowed to."""
    with transaction.atomic():
        locked = (
            Expense.objects.select_for_update(of=("self",))
            .select_related("group")
            .get(pk=expense.pk)
        )
        membership = _validate_expense_group_membership(locked.group, user)
        if not can_modify_expense(locked, user, membership=membership):
            raise ExpenseEditForbidden()
        group = locked.group
        locked.delete()
        # Deleting an expense must not contradict completed settlements.
        from apps.settlements.services import ensure_settlements_consistent

        ensure_settlements_consistent(group)
