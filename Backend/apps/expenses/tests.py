"""
Tests for the expenses app (Task 3): split calculators, expense CRUD, group
scoping and permissions.

Run with:
    python manage.py test apps.expenses -v 2

All tests use ``force_authenticate`` (plus one JWT test) and Django's isolated
test database, so the configured PostgreSQL database is never touched.
"""

from decimal import Decimal
from unittest import mock

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from apps.groups.models import Group, GroupMember
from apps.receipts.models import Receipt

from . import services
from .models import Expense, ExpenseSplit, SplitType

User = get_user_model()

EXPENSES_URL = "/api/expenses/"


def detail_url(pk):
    return f"/api/expenses/{pk}/"


def group_expenses_url(group_id):
    return f"/api/groups/{group_id}/expenses/"


# ---------------------------------------------------------------------------
# Pure calculation helpers
# ---------------------------------------------------------------------------


class EqualSplitCalculationTests(TestCase):
    def test_equal_split_of_ten_among_three_distributes_leftover_cent(self):
        shares = services.calculate_equal_split("10.00", [1, 2, 3])
        self.assertEqual(
            [row["share_amount"] for row in shares],
            [Decimal("3.34"), Decimal("3.33"), Decimal("3.33")],
        )
        self.assertEqual(sum(row["share_amount"] for row in shares), Decimal("10.00"))
        self.assertTrue(all(row["percentage"] is None for row in shares))

    def test_equal_split_divides_evenly(self):
        shares = services.calculate_equal_split(Decimal("12.00"), [4, 5, 6, 7])
        self.assertEqual(
            [row["share_amount"] for row in shares],
            [Decimal("3.00")] * 4,
        )

    def test_equal_split_of_five_cents_among_two(self):
        shares = services.calculate_equal_split("0.05", [1, 2])
        self.assertEqual(
            [row["share_amount"] for row in shares],
            [Decimal("0.03"), Decimal("0.02")],
        )

    def test_equal_split_of_single_cent_among_three(self):
        shares = services.calculate_equal_split("0.01", [1, 2, 3])
        self.assertEqual(
            [row["share_amount"] for row in shares],
            [Decimal("0.01"), Decimal("0.00"), Decimal("0.00")],
        )

    def test_equal_split_accepts_dict_entries(self):
        shares = services.calculate_equal_split(
            "9.00", [{"user_id": 3}, {"user_id": 1}, {"user_id": 2}]
        )
        self.assertEqual([row["user_id"] for row in shares], [3, 1, 2])
        self.assertEqual(
            [row["share_amount"] for row in shares],
            [Decimal("3.00")] * 3,
        )

    def test_equal_split_rejects_duplicate_users(self):
        with self.assertRaises(ValidationError) as ctx:
            services.calculate_equal_split("10.00", [1, 1])
        self.assertIn("splits", ctx.exception.detail)

    def test_equal_split_rejects_empty_participants(self):
        with self.assertRaises(ValidationError):
            services.calculate_equal_split("10.00", [])

    def test_equal_split_rejects_invalid_user_ids(self):
        for bad in ([0], [-1], ["abc"], [None], [True]):
            with self.subTest(bad=bad):
                with self.assertRaises(ValidationError):
                    services.calculate_equal_split("10.00", bad)


class ExactAndUnequalSplitTests(TestCase):
    def test_exact_split_keeps_individual_amounts(self):
        shares = services.calculate_exact_split(
            "100.00",
            [
                {"user_id": 1, "amount": "70.00"},
                {"user_id": 2, "amount": "30.00"},
            ],
        )
        self.assertEqual(
            [(row["user_id"], row["share_amount"]) for row in shares],
            [(1, Decimal("70.00")), (2, Decimal("30.00"))],
        )

    def test_exact_split_allows_zero_share(self):
        shares = services.calculate_exact_split(
            "25.50",
            [
                {"user_id": 1, "amount": "25.50"},
                {"user_id": 2, "amount": "0"},
            ],
        )
        self.assertEqual(shares[1]["share_amount"], Decimal("0.00"))

    def test_exact_split_handles_three_way_cent_remainder(self):
        shares = services.calculate_exact_split(
            "100.00",
            [
                {"user_id": 1, "amount": Decimal("33.33")},
                {"user_id": 2, "amount": Decimal("33.33")},
                {"user_id": 3, "amount": Decimal("33.34")},
            ],
        )
        self.assertEqual(
            sum(row["share_amount"] for row in shares), Decimal("100.00")
        )

    def test_unequal_split_is_alias_for_exact(self):
        rows = [
            {"user_id": 1, "amount": "40.25"},
            {"user_id": 2, "amount": "9.75"},
        ]
        self.assertEqual(
            services.calculate_unequal_split("50.00", rows),
            services.calculate_exact_split("50.00", rows),
        )

    def test_exact_split_rejects_sum_mismatch(self):
        with self.assertRaises(ValidationError) as ctx:
            services.calculate_exact_split(
                "100.00",
                [
                    {"user_id": 1, "amount": "70.00"},
                    {"user_id": 2, "amount": "29.99"},
                ],
            )
        self.assertIn("must equal the expense amount", str(ctx.exception.detail))

    def test_exact_split_rejects_sum_over_total(self):
        with self.assertRaises(ValidationError):
            services.calculate_exact_split(
                "100.00",
                [
                    {"user_id": 1, "amount": "70.00"},
                    {"user_id": 2, "amount": "30.01"},
                ],
            )

    def test_exact_split_rejects_negative_share(self):
        with self.assertRaises(ValidationError):
            services.calculate_exact_split(
                "100.00",
                [
                    {"user_id": 1, "amount": "-10.00"},
                    {"user_id": 2, "amount": "110.00"},
                ],
            )

    def test_exact_split_rejects_more_than_two_decimals(self):
        with self.assertRaises(ValidationError):
            services.calculate_exact_split(
                "1.00",
                [
                    {"user_id": 1, "amount": "0.333"},
                    {"user_id": 2, "amount": "0.667"},
                ],
            )

    def test_exact_split_rejects_missing_or_invalid_amount(self):
        for bad_entry in (
            {"user_id": 1},
            {"user_id": 1, "amount": None},
            {"user_id": 1, "amount": "abc"},
            {"user_id": 1, "amount": True},
        ):
            with self.subTest(bad_entry=bad_entry):
                with self.assertRaises(ValidationError):
                    services.calculate_exact_split("10.00", [bad_entry])

    def test_exact_split_rejects_duplicate_members(self):
        with self.assertRaises(ValidationError):
            services.calculate_exact_split(
                "10.00",
                [
                    {"user_id": 1, "amount": "4.00"},
                    {"user_id": 1, "amount": "6.00"},
                ],
            )


class PercentageSplitCalculationTests(TestCase):
    def test_percentage_split_computes_amounts(self):
        shares = services.calculate_percentage_split(
            "200.00",
            [
                {"user_id": 1, "percentage": "60"},
                {"user_id": 2, "percentage": "40"},
            ],
        )
        self.assertEqual(
            [row["share_amount"] for row in shares],
            [Decimal("120.00"), Decimal("80.00")],
        )
        self.assertEqual(
            [row["percentage"] for row in shares],
            [Decimal("60.0000"), Decimal("40.0000")],
        )

    def test_percentage_split_distributes_remainder_using_largest_remainder(self):
        shares = services.calculate_percentage_split(
            "10.00",
            [
                {"user_id": 1, "percentage": "33.3333"},
                {"user_id": 2, "percentage": "33.3333"},
                {"user_id": 3, "percentage": "33.3334"},
            ],
        )
        amounts = [row["share_amount"] for row in shares]
        self.assertEqual(sum(amounts), Decimal("10.00"))
        # Raw shares: 3.33333, 3.33333, 3.33334 -> floors 3.33 each, 1 cent
        # leftover goes to user 3 (largest remainder).
        self.assertEqual(amounts, [Decimal("3.33"), Decimal("3.33"), Decimal("3.34")])

    def test_percentage_split_tie_breaks_by_input_order(self):
        shares = services.calculate_percentage_split(
            "0.05",
            [
                {"user_id": 1, "percentage": "50"},
                {"user_id": 2, "percentage": "50"},
            ],
        )
        self.assertEqual(
            [row["share_amount"] for row in shares],
            [Decimal("0.03"), Decimal("0.02")],
        )

    def test_percentage_split_handles_many_thirds(self):
        shares = services.calculate_percentage_split(
            "100.00", [{"user_id": uid, "percentage": "33.33"} for uid in (1, 2)]
            + [{"user_id": 3, "percentage": "33.34"}],
        )
        self.assertEqual(
            [row["share_amount"] for row in shares],
            [Decimal("33.33"), Decimal("33.33"), Decimal("33.34")],
        )

    def test_percentage_split_accepts_zero_percent_member(self):
        shares = services.calculate_percentage_split(
            "50.00",
            [
                {"user_id": 1, "percentage": "100"},
                {"user_id": 2, "percentage": "0"},
            ],
        )
        self.assertEqual(
            [row["share_amount"] for row in shares],
            [Decimal("50.00"), Decimal("0.00")],
        )

    def test_percentage_split_rejects_sum_not_100(self):
        for second in ("49.99", "50.01"):
            with self.subTest(second=second):
                with self.assertRaises(ValidationError) as ctx:
                    services.calculate_percentage_split(
                        "50.00",
                        [
                            {"user_id": 1, "percentage": "50"},
                            {"user_id": 2, "percentage": second},
                        ],
                    )
                self.assertIn("Sum of percentages must equal 100", str(ctx.exception.detail))
        with self.assertRaises(ValidationError) as ctx:
            services.calculate_percentage_split(
                "50.00",
                [
                    {"user_id": 1, "percentage": "40"},
                    {"user_id": 2, "percentage": "30"},
                ],
            )
        self.assertIn("Sum of percentages must equal 100", str(ctx.exception.detail))

    def test_percentage_split_rejects_out_of_range_values(self):
        for pct in ("-1", "100.0001", "150"):
            with self.subTest(pct=pct):
                with self.assertRaises(ValidationError):
                    services.calculate_percentage_split(
                        "10.00", [{"user_id": 1, "percentage": pct}]
                    )

    def test_percentage_split_rejects_missing_or_invalid_percentage(self):
        for bad_entry in (
            {"user_id": 1},
            {"user_id": 1, "percentage": None},
            {"user_id": 1, "percentage": "abc"},
        ):
            with self.subTest(bad_entry=bad_entry):
                with self.assertRaises(ValidationError):
                    services.calculate_percentage_split("10.00", [bad_entry])

    def test_percentage_split_rejects_too_many_decimals(self):
        with self.assertRaises(ValidationError):
            services.calculate_percentage_split(
                "10.00",
                [
                    {"user_id": 1, "percentage": "50.12345"},
                    {"user_id": 2, "percentage": "49.87655"},
                ],
            )


class SplitDispatchTests(TestCase):
    def test_dispatch_selects_calculator_for_each_type(self):
        equal = services.calculate_splits("10.00", "equal", [{"user_id": 1}, {"user_id": 2}])
        self.assertEqual([r["share_amount"] for r in equal], [Decimal("5.00")] * 2)

        exact = services.calculate_splits(
            "10.00",
            "exact",
            [{"user_id": 1, "amount": "6.00"}, {"user_id": 2, "amount": "4.00"}],
        )
        self.assertEqual([r["share_amount"] for r in exact], [Decimal("6.00"), Decimal("4.00")])

        unequal = services.calculate_splits(
            "10.00",
            "unequal",
            [{"user_id": 1, "amount": "7.00"}, {"user_id": 2, "amount": "3.00"}],
        )
        self.assertEqual([r["share_amount"] for r in unequal], [Decimal("7.00"), Decimal("3.00")])

        pct = services.calculate_splits(
            "10.00",
            "percentage",
            [{"user_id": 1, "percentage": "25"}, {"user_id": 2, "percentage": "75"}],
        )
        self.assertEqual([r["share_amount"] for r in pct], [Decimal("2.50"), Decimal("7.50")])

    def test_dispatch_is_case_insensitive_and_trims(self):
        shares = services.calculate_splits("8.00", "  EQUAL ", [{"user_id": 1}, {"user_id": 2}])
        self.assertEqual([r["share_amount"] for r in shares], [Decimal("4.00")] * 2)

    def test_dispatch_rejects_unknown_split_type(self):
        with self.assertRaises(ValidationError) as ctx:
            services.calculate_splits("10.00", "weighted", [{"user_id": 1}])
        self.assertIn("split_type", ctx.exception.detail)

    def test_total_validation(self):
        for bad_total in ("0", "-5.00", "10.001", "abc", True):
            with self.subTest(bad_total=bad_total):
                with self.assertRaises(ValidationError):
                    services.calculate_equal_split(bad_total, [1, 2])

    def test_quantize_helpers(self):
        self.assertEqual(services.quantize_money("10.005"), Decimal("10.01"))
        self.assertEqual(services.to_cents(Decimal("12.34")), 1234)
        self.assertEqual(services.from_cents(1234), Decimal("12.34"))
        self.assertEqual(sum(services.from_cents(c) for c in (1, 2)), Decimal("0.03"))


# ---------------------------------------------------------------------------
# API + model tests
# ---------------------------------------------------------------------------


class ExpenseAPITestBase(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user(
            email="admin@example.com", full_name="Ada Admin", password=None
        )
        cls.member = User.objects.create_user(
            email="member@example.com", full_name="Mia Member", password=None
        )
        cls.member2 = User.objects.create_user(
            email="member2@example.com", full_name="Max Member", password=None
        )
        cls.removed = User.objects.create_user(
            email="removed@example.com", full_name="Rita Removed", password=None
        )
        cls.outsider = User.objects.create_user(
            email="outsider@example.com", full_name="Oscar Outsider", password=None
        )

        cls.group = Group.objects.create(
            name="Trip", currency="USD", created_by=cls.admin
        )
        GroupMember.objects.create(
            group=cls.group, user=cls.admin, role=GroupMember.Role.ADMIN, is_active=True
        )
        GroupMember.objects.create(
            group=cls.group, user=cls.member, role=GroupMember.Role.MEMBER, is_active=True
        )
        GroupMember.objects.create(
            group=cls.group, user=cls.member2, role=GroupMember.Role.MEMBER, is_active=True
        )
        GroupMember.objects.create(
            group=cls.group, user=cls.removed, role=GroupMember.Role.MEMBER, is_active=False
        )

        cls.other_group = Group.objects.create(
            name="Office", currency="EUR", created_by=cls.outsider
        )
        GroupMember.objects.create(
            group=cls.other_group,
            user=cls.outsider,
            role=GroupMember.Role.ADMIN,
            is_active=True,
        )

    def auth(self, user):
        self.client.force_authenticate(user=user)

    def make_expense(self, *, group=None, created_by=None, **overrides):
        group = group or self.group
        created_by = created_by or self.admin
        defaults = {
            "group": group,
            "title": "Dinner",
            "amount": Decimal("30.00"),
            "currency": group.currency,
            "paid_by": created_by,
            "created_by": created_by,
            "category": "food",
        }
        defaults.update(overrides)
        return Expense.objects.create(**defaults)

    def create_equal_expense(self, *, created_by=None, **overrides):
        created_by = created_by or self.admin
        payload = {
            "group": self.group.id,
            "title": "Dinner",
            "amount": "30.00",
            "paid_by": created_by.id,
            "split_type": "equal",
            "splits": [{"user_id": self.admin.id}, {"user_id": self.member.id}],
        }
        payload.update(overrides)
        self.auth(created_by)
        response = self.client.post(EXPENSES_URL, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        return Expense.objects.get(pk=response.data["id"])


class ExpenseCreationAPITests(ExpenseAPITestBase):
    def test_expense_endpoints_require_authentication(self):
        expense = self.create_equal_expense()
        self.client.force_authenticate(user=None)
        self.assertEqual(
            self.client.get(EXPENSES_URL).status_code, status.HTTP_401_UNAUTHORIZED
        )
        response = self.client.post(EXPENSES_URL, {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(
            self.client.get(detail_url(expense.pk)).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.patch(detail_url(expense.pk), {}, format="json").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.delete(detail_url(expense.pk)).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.get(group_expenses_url(self.group.id)).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(Expense.objects.count(), 1)

    def test_jwt_authentication_can_create_expense(self):
        refresh = RefreshToken.for_user(self.member)
        self.client.force_authenticate(user=None)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")
        response = self.client.post(
            EXPENSES_URL,
            {
                "group": self.group.id,
                "title": "Taxi",
                "amount": "18.50",
                "split_type": "equal",
                "splits": [self.admin.id, self.member.id],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["paidBy"], self.member.id)
        self.assertEqual(response.data["createdBy"], self.member.id)

    def test_create_equal_expense_with_snake_case_payload(self):
        self.auth(self.member)
        response = self.client.post(
            EXPENSES_URL,
            {
                "group": self.group.id,
                "title": "  Dinner  ",
                "description": "  Team dinner ",
                "amount": "30.00",
                "paid_by": self.member.id,
                "category": " Food ",
                "expense_date": "2026-12-01",
                "split_type": "equal",
                "splits": [{"user_id": self.admin.id}, {"user_id": self.member.id}, {"user_id": self.member2.id}],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        data = response.data
        self.assertEqual(data["title"], "Dinner")
        self.assertEqual(data["description"], "Team dinner")
        self.assertEqual(data["amount"], "30.00")
        self.assertEqual(data["currency"], "USD")
        self.assertEqual(data["paid_by"], self.member.id)
        self.assertEqual(data["paidBy"], self.member.id)
        self.assertEqual(data["payer"]["id"], self.member.id)
        self.assertEqual(data["created_by"], self.member.id)
        self.assertEqual(data["createdBy"], self.member.id)
        self.assertEqual(data["creator"]["email"], "member@example.com")
        self.assertEqual(data["group"], self.group.id)
        self.assertEqual(data["groupId"], self.group.id)
        self.assertEqual(data["group_name"], "Trip")
        self.assertEqual(data["category"], "food")
        self.assertEqual(data["expense_date"], "2026-12-01")
        self.assertEqual(data["date"], "2026-12-01")
        self.assertEqual(data["split_type"], "equal")
        self.assertEqual(data["splitType"], "equal")
        self.assertIsNone(data["receipt"])
        self.assertIsNone(data["receiptId"])
        self.assertEqual(len(data["splits"]), 3)

        expense = Expense.objects.get(pk=data["id"])
        self.assertEqual(expense.created_by, self.member)
        shares = list(expense.splits.order_by("user_id").values_list("share_amount", flat=True))
        self.assertEqual(shares, [Decimal("10.00")] * 3)
        self.assertEqual(sum(shares), expense.amount)
        for split in data["splits"]:
            self.assertEqual(split["share_amount"], "10.00")
            self.assertEqual(split["shareAmount"], "10.00")
            self.assertEqual(split["amount"], "10.00")
            self.assertEqual(split["split_type"], "equal")
            self.assertEqual(split["splitType"], "equal")
            self.assertEqual(split["user_id"], split["userId"])
            self.assertIn("full_name", split["user"])

    def test_create_equal_expense_with_frontend_camel_case_payload(self):
        self.auth(self.member)
        response = self.client.post(
            EXPENSES_URL,
            {
                "groupId": self.group.id,
                "title": "Museum tickets",
                "amount": 45.5,
                "paidBy": self.admin.id,
                "date": "2026-11-20",
                "splitType": "equal",
                "splits": [
                    {"userId": self.admin.id},
                    {"userId": self.member.id},
                ],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["amount"], "45.50")
        self.assertEqual(response.data["expense_date"], "2026-11-20")
        self.assertEqual(response.data["paid_by"], self.admin.id)
        self.assertEqual(
            sorted(s["amount"] for s in response.data["splits"]),
            ["22.75", "22.75"],
        )
        self.assertEqual(response.data["created_by"], self.member.id)

    def test_create_expense_defaults(self):
        self.auth(self.admin)
        response = self.client.post(
            EXPENSES_URL,
            {
                "group": self.group.id,
                "title": "Snacks",
                "amount": "9.00",
                "splits": [{"userId": self.admin.id}, {"userId": self.member.id}, {"userId": self.member2.id}],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        data = response.data
        self.assertEqual(data["currency"], "USD")
        self.assertEqual(data["paid_by"], self.admin.id)
        self.assertEqual(data["expense_date"], timezone.localdate().isoformat())
        self.assertEqual(data["description"], "")
        self.assertEqual(data["category"], "")
        self.assertEqual(data["splitType"], "equal")
        amounts = sorted(s["amount"] for s in data["splits"])
        self.assertEqual(amounts, ["3.00", "3.00", "3.00"])
        self.assertEqual(
            sum(Decimal(a) for a in amounts), Decimal("9.00")
        )

    def test_equal_split_rounding_through_api(self):
        self.auth(self.admin)
        response = self.client.post(
            EXPENSES_URL,
            {
                "group": self.group.id,
                "title": "Pizza",
                "amount": "10.00",
                "split_type": "equal",
                "splits": [
                    {"userId": self.admin.id},
                    {"userId": self.member.id},
                    {"userId": self.member2.id},
                ],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        amounts = [Decimal(s["amount"]) for s in response.data["splits"]]
        self.assertEqual(amounts, [Decimal("3.34"), Decimal("3.33"), Decimal("3.33")])
        self.assertEqual(sum(amounts), Decimal("10.00"))

    def test_create_exact_amount_split(self):
        self.auth(self.member)
        response = self.client.post(
            EXPENSES_URL,
            {
                "groupId": self.group.id,
                "title": "Groceries",
                "amount": "100.00",
                "paidBy": self.admin.id,
                "splitType": "exact",
                "splits": [
                    {"userId": self.admin.id, "amount": "70.50"},
                    {"userId": self.member.id, "shareAmount": "29.50"},
                ],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["splitType"], "exact")
        shares = {s["userId"]: s["amount"] for s in response.data["splits"]}
        self.assertEqual(shares, {self.admin.id: "70.50", self.member.id: "29.50"})
        self.assertEqual(
            {s["splitType"] for s in response.data["splits"]}, {"exact"}
        )

    def test_create_unequal_split(self):
        self.auth(self.admin)
        response = self.client.post(
            EXPENSES_URL,
            {
                "group": self.group.id,
                "title": "Hotel",
                "amount": "300.00",
                "split_type": "unequal",
                "splits": [
                    {"user_id": self.admin.id, "amount": "200.00"},
                    {"user_id": self.member.id, "amount": "60.00"},
                    {"user_id": self.member2.id, "amount": "40.00"},
                ],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["splitType"], "unequal")
        shares = {s["userId"]: Decimal(s["amount"]) for s in response.data["splits"]}
        self.assertEqual(
            shares,
            {
                self.admin.id: Decimal("200.00"),
                self.member.id: Decimal("60.00"),
                self.member2.id: Decimal("40.00"),
            },
        )
        self.assertEqual(
            sum(shares.values()), Decimal("300.00")
        )

    def test_create_percentage_split_with_rounding(self):
        self.auth(self.admin)
        response = self.client.post(
            EXPENSES_URL,
            {
                "groupId": self.group.id,
                "title": "Utilities",
                "amount": "10.00",
                "splitType": "percentage",
                "splits": [
                    {"userId": self.admin.id, "percentage": "33.3333"},
                    {"userId": self.member.id, "percentage": "33.3333"},
                    {"userId": self.member2.id, "percentage": "33.3334"},
                ],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["splitType"], "percentage")
        shares = {s["userId"]: s for s in response.data["splits"]}
        self.assertEqual(shares[self.admin.id]["amount"], "3.33")
        self.assertEqual(shares[self.member.id]["amount"], "3.33")
        self.assertEqual(shares[self.member2.id]["amount"], "3.34")
        self.assertEqual(shares[self.admin.id]["percentage"], "33.3333")
        self.assertEqual(
            sum(Decimal(s["amount"]) for s in response.data["splits"]),
            Decimal("10.00"),
        )
        expense = Expense.objects.get(pk=response.data["id"])
        self.assertTrue(
            all(s.split_type == "percentage" for s in expense.splits.all())
        )

    def test_split_type_is_inferred_from_split_rows(self):
        self.auth(self.admin)
        response = self.client.post(
            EXPENSES_URL,
            {
                "group": self.group.id,
                "title": "Inferred exact",
                "amount": "20.00",
                "splits": [
                    {"userId": self.admin.id, "amount": "12.00"},
                    {"userId": self.member.id, "amount": "8.00"},
                ],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["splitType"], "exact")

        response = self.client.post(
            EXPENSES_URL,
            {
                "group": self.group.id,
                "title": "Inferred percentage",
                "amount": "20.00",
                "splits": [
                    {"userId": self.admin.id, "percentage": "25"},
                    {"userId": self.member.id, "percentage": "75"},
                ],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["splitType"], "percentage")

    def test_splits_as_json_string_accepted(self):
        self.auth(self.admin)
        response = self.client.post(
            EXPENSES_URL,
            {
                "group": self.group.id,
                "title": "JSON string splits",
                "amount": "10.00",
                "split_type": "equal",
                "splits": f'[{{"user_id": {self.admin.id}}}, {{"user_id": {self.member.id}}}]',
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(len(response.data["splits"]), 2)

    # --- validation errors -------------------------------------------------

    def test_non_member_cannot_create_expense(self):
        self.auth(self.outsider)
        response = self.client.post(
            EXPENSES_URL,
            {
                "group": self.group.id,
                "title": "Intrusion",
                "amount": "10.00",
                "splits": [{"user_id": self.outsider.id}],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("active member", response.data["detail"])
        self.assertEqual(Expense.objects.count(), 0)

    def test_removed_member_cannot_create_expense(self):
        self.auth(self.removed)
        response = self.client.post(
            EXPENSES_URL,
            {
                "group": self.group.id,
                "title": "After removal",
                "amount": "10.00",
                "splits": [{"user_id": self.removed.id}],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Expense.objects.count(), 0)

    def test_payer_must_be_active_group_member(self):
        for payer in (self.outsider, self.removed):
            with self.subTest(payer=payer.email):
                self.auth(self.admin)
                response = self.client.post(
                    EXPENSES_URL,
                    {
                        "group": self.group.id,
                        "title": "Bad payer",
                        "amount": "10.00",
                        "paid_by": payer.id,
                        "splits": [{"user_id": self.admin.id}],
                    },
                    format="json",
                )
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("paid_by", response.data)
        self.assertEqual(Expense.objects.count(), 0)

    def test_all_split_members_must_be_active_group_members(self):
        for bad_user in (self.outsider, self.removed):
            with self.subTest(bad_user=bad_user.email):
                self.auth(self.admin)
                response = self.client.post(
                    EXPENSES_URL,
                    {
                        "group": self.group.id,
                        "title": "Bad split",
                        "amount": "10.00",
                        "split_type": "equal",
                        "splits": [
                            {"user_id": self.admin.id},
                            {"user_id": bad_user.id},
                        ],
                    },
                    format="json",
                )
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("splits", response.data)
        self.assertEqual(Expense.objects.count(), 0)
        self.assertEqual(ExpenseSplit.objects.count(), 0)

    def test_share_sum_mismatch_rejected_for_all_types(self):
        self.auth(self.admin)
        base = {"group": self.group.id, "title": "Mismatch", "amount": "100.00"}
        exact = dict(
            base,
            split_type="exact",
            splits=[
                {"user_id": self.admin.id, "amount": "60.00"},
                {"user_id": self.member.id, "amount": "30.00"},
            ],
        )
        response = self.client.post(EXPENSES_URL, exact, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("splits", response.data)

        percentage = dict(
            base,
            split_type="percentage",
            splits=[
                {"user_id": self.admin.id, "percentage": "60"},
                {"user_id": self.member.id, "percentage": "30"},
            ],
        )
        response = self.client.post(EXPENSES_URL, percentage, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("splits", response.data)
        self.assertEqual(Expense.objects.count(), 0)

    def test_negative_split_amount_rejected(self):
        self.auth(self.admin)
        response = self.client.post(
            EXPENSES_URL,
            {
                "group": self.group.id,
                "title": "Negative share",
                "amount": "100.00",
                "split_type": "exact",
                "splits": [
                    {"user_id": self.admin.id, "amount": "-20.00"},
                    {"user_id": self.member.id, "amount": "120.00"},
                ],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("splits", response.data)
        self.assertEqual(Expense.objects.count(), 0)

    def test_invalid_amounts_rejected(self):
        self.auth(self.admin)
        for bad_amount in ("0", "-10.00", "10.001", "abc", None):
            with self.subTest(bad_amount=bad_amount):
                response = self.client.post(
                    EXPENSES_URL,
                    {
                        "group": self.group.id,
                        "title": "Bad amount",
                        "amount": bad_amount,
                        "splits": [{"user_id": self.admin.id}],
                    },
                    format="json",
                )
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("amount", response.data)
        self.assertEqual(Expense.objects.count(), 0)

    def test_negative_percentage_and_over_100_rejected(self):
        self.auth(self.admin)
        for pct in ("-10", "100.5"):
            with self.subTest(pct=pct):
                response = self.client.post(
                    EXPENSES_URL,
                    {
                        "group": self.group.id,
                        "title": "Bad pct",
                        "amount": "10.00",
                        "split_type": "percentage",
                        "splits": [
                            {"user_id": self.admin.id, "percentage": pct},
                            {"user_id": self.member.id, "percentage": "100"},
                        ],
                    },
                    format="json",
                )
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Expense.objects.count(), 0)

    def test_missing_required_fields_rejected(self):
        self.auth(self.admin)
        for payload in (
            {},
            {"group": self.group.id, "amount": "10.00", "splits": [{"user_id": self.admin.id}]},
            {"group": self.group.id, "title": "No amount", "splits": [{"user_id": self.admin.id}]},
            {"group": self.group.id, "title": "No splits", "amount": "10.00"},
            {"group": self.group.id, "title": "Empty splits", "amount": "10.00", "splits": []},
            {"title": "No group", "amount": "10.00", "splits": [{"user_id": self.admin.id}]},
        ):
            with self.subTest(payload=payload):
                response = self.client.post(EXPENSES_URL, payload, format="json")
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Expense.objects.count(), 0)

    def test_blank_title_rejected(self):
        self.auth(self.admin)
        response = self.client.post(
            EXPENSES_URL,
            {
                "group": self.group.id,
                "title": "   ",
                "amount": "10.00",
                "splits": [{"user_id": self.admin.id}],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("title", response.data)

    def test_currency_must_match_group_currency(self):
        self.auth(self.admin)
        response = self.client.post(
            EXPENSES_URL,
            {
                "group": self.group.id,
                "title": "Wrong currency",
                "amount": "10.00",
                "currency": "EUR",
                "splits": [{"user_id": self.admin.id}],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("currency", response.data)
        self.assertEqual(Expense.objects.count(), 0)

    def test_unsupported_split_type_rejected(self):
        self.auth(self.admin)
        response = self.client.post(
            EXPENSES_URL,
            {
                "group": self.group.id,
                "title": "Weighted",
                "amount": "10.00",
                "split_type": "weighted",
                "splits": [{"user_id": self.admin.id}],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("split_type", response.data)

    def test_exact_split_requires_amounts_on_each_row(self):
        self.auth(self.admin)
        response = self.client.post(
            EXPENSES_URL,
            {
                "group": self.group.id,
                "title": "Missing amount",
                "amount": "10.00",
                "split_type": "exact",
                "splits": [
                    {"user_id": self.admin.id, "amount": "5.00"},
                    {"user_id": self.member.id},
                ],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("splits", response.data)

    def test_percentage_split_requires_percentage_on_each_row(self):
        self.auth(self.admin)
        response = self.client.post(
            EXPENSES_URL,
            {
                "group": self.group.id,
                "title": "Missing pct",
                "amount": "10.00",
                "split_type": "percentage",
                "splits": [
                    {"user_id": self.admin.id, "percentage": "50"},
                    {"user_id": self.member.id},
                ],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("splits", response.data)

    def test_duplicate_split_members_rejected(self):
        self.auth(self.admin)
        response = self.client.post(
            EXPENSES_URL,
            {
                "group": self.group.id,
                "title": "Duplicate",
                "amount": "10.00",
                "split_type": "equal",
                "splits": [{"user_id": self.admin.id}, {"user_id": self.admin.id}],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("splits", response.data)

    def test_unknown_group_returns_400(self):
        self.auth(self.admin)
        response = self.client.post(
            EXPENSES_URL,
            {
                "group": 99999,
                "title": "Ghost group",
                "amount": "10.00",
                "splits": [{"user_id": self.admin.id}],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("group", response.data)

    def test_expense_creation_is_atomic(self):
        self.auth(self.admin)
        with mock.patch(
            "apps.expenses.services._create_split_rows",
            side_effect=RuntimeError("boom"),
        ):
            with self.assertRaises(RuntimeError):
                self.client.post(
                    EXPENSES_URL,
                    {
                        "group": self.group.id,
                        "title": "Rollback",
                        "amount": "10.00",
                        "splits": [{"user_id": self.admin.id}],
                    },
                    format="json",
                )
        self.assertEqual(Expense.objects.count(), 0)
        self.assertEqual(ExpenseSplit.objects.count(), 0)

    # --- receipts ----------------------------------------------------------

    def _confirmed_receipt(self, *, group=None, uploader=None, **overrides):
        group = group or self.group
        uploader = uploader or self.admin
        defaults = {
            "group": group,
            "uploaded_by": uploader,
            "image": "receipts/sample.png",
            "merchant_name": "Cafe",
            "extracted_total": Decimal("12.69"),
            "ocr_status": Receipt.OCRStatus.PROCESSED,
            "is_confirmed": True,
            "confirmed_at": timezone.now(),
        }
        defaults.update(overrides)
        return Receipt.objects.create(**defaults)

    def test_create_expense_with_confirmed_receipt(self):
        receipt = self._confirmed_receipt(uploader=self.member)
        self.auth(self.member)
        response = self.client.post(
            EXPENSES_URL,
            {
                "groupId": self.group.id,
                "title": "Cafe",
                "amount": "12.69",
                "splitType": "equal",
                "splits": [{"userId": self.admin.id}, {"userId": self.member.id}],
                "receiptId": receipt.id,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["receipt"], receipt.id)
        self.assertEqual(response.data["receiptId"], receipt.id)
        expense = Expense.objects.get(pk=response.data["id"])
        self.assertEqual(expense.receipt_id, receipt.id)

    def test_unconfirmed_receipt_cannot_be_attached(self):
        receipt = self._confirmed_receipt(is_confirmed=False, confirmed_at=None)
        self.auth(self.member)
        response = self.client.post(
            EXPENSES_URL,
            {
                "group": self.group.id,
                "title": "Cafe",
                "amount": "12.69",
                "splits": [{"user_id": self.member.id}],
                "receipt": receipt.id,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("receipt", response.data)
        self.assertEqual(Expense.objects.count(), 0)

    def test_receipt_from_other_group_cannot_be_attached(self):
        receipt = self._confirmed_receipt(group=self.other_group, uploader=self.outsider)
        self.auth(self.admin)
        response = self.client.post(
            EXPENSES_URL,
            {
                "group": self.group.id,
                "title": "Stolen receipt",
                "amount": "12.69",
                "splits": [{"user_id": self.admin.id}],
                "receipt": receipt.id,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("receipt", response.data)
        self.assertEqual(Expense.objects.count(), 0)


class ExpenseReadAPITests(ExpenseAPITestBase):
    def setUp(self):
        self.expense = self.create_equal_expense(created_by=self.admin)
        self.other_expense = self.make_expense(
            group=self.other_group, created_by=self.outsider, title="Other office"
        )

    def test_list_only_returns_expenses_from_users_groups(self):
        self.auth(self.member)
        response = self.client.get(EXPENSES_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [row["id"] for row in response.data]
        self.assertEqual(ids, [self.expense.id])

        self.auth(self.outsider)
        response = self.client.get(EXPENSES_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([row["id"] for row in response.data], [self.other_expense.id])

        self.auth(self.removed)
        response = self.client.get(EXPENSES_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])

    def test_list_filter_by_group(self):
        second_group_expense = self._create_second_group_expense()
        self.auth(self.member)
        response = self.client.get(EXPENSES_URL, {"group": self.group.id})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([row["id"] for row in response.data], [self.expense.id])

        response = self.client.get(EXPENSES_URL, {"groupId": second_group_expense.group_id})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([row["id"] for row in response.data], [second_group_expense.id])

        # Filtering by a group the caller is not in returns an empty list.
        response = self.client.get(EXPENSES_URL, {"group": self.other_group.id})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])

    def _create_second_group_expense(self):
        from django.contrib.auth import get_user_model as _get

        group2 = Group.objects.create(name="Second", currency="USD", created_by=self.admin)
        GroupMember.objects.create(
            group=group2, user=self.admin, role=GroupMember.Role.ADMIN, is_active=True
        )
        GroupMember.objects.create(
            group=group2, user=self.member, role=GroupMember.Role.MEMBER, is_active=True
        )
        return self.make_expense(group=group2, created_by=self.admin, title="Second group expense")

    def test_list_invalid_group_filter_returns_400(self):
        self.auth(self.member)
        response = self.client.get(EXPENSES_URL, {"group": "abc"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("group", response.data)

    def test_retrieve_for_group_members(self):
        self.auth(self.member)
        response = self.client.get(detail_url(self.expense.id))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], self.expense.id)
        self.assertEqual(response.data["splitType"], "equal")
        self.assertEqual(len(response.data["splits"]), 2)
        self.assertEqual(response.data["splits"][0]["user"]["id"], self.admin.id)

    def test_retrieve_hidden_from_non_members(self):
        self.auth(self.outsider)
        response = self.client.get(detail_url(self.expense.id))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

        self.auth(self.removed)
        response = self.client.get(detail_url(self.expense.id))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_retrieve_unknown_returns_404(self):
        self.auth(self.member)
        self.assertEqual(
            self.client.get(detail_url(999999)).status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_group_expenses_endpoint(self):
        self.auth(self.member)
        response = self.client.get(group_expenses_url(self.group.id))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([row["id"] for row in response.data], [self.expense.id])

        self.auth(self.outsider)
        response = self.client.get(group_expenses_url(self.other_group.id))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([row["id"] for row in response.data], [self.other_expense.id])
        # Outsider cannot list another group's expenses.
        response = self.client.get(group_expenses_url(self.group.id))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        response = self.client.get(group_expenses_url(999999))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

        self.auth(self.admin)
        response = self.client.get(group_expenses_url(self.other_group.id))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_group_expenses_scoped_to_requested_group(self):
        group2 = Group.objects.create(name="Second", currency="USD", created_by=self.admin)
        GroupMember.objects.create(
            group=group2, user=self.admin, role=GroupMember.Role.ADMIN, is_active=True
        )
        other = self.make_expense(group=group2, created_by=self.admin, title="Elsewhere")
        self.auth(self.admin)
        response = self.client.get(group_expenses_url(group2.id))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([row["id"] for row in response.data], [other.id])

    def test_put_is_not_allowed(self):
        self.auth(self.admin)
        response = self.client.put(detail_url(self.expense.id), {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
        response = self.client.put(EXPENSES_URL, {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)


class ExpenseUpdateDeleteAPITests(ExpenseAPITestBase):
    def test_creator_member_can_patch_scalar_fields(self):
        expense = self.create_equal_expense(created_by=self.member)
        self.auth(self.member)
        response = self.client.patch(
            detail_url(expense.id),
            {"title": "Updated dinner", "description": "With dessert", "category": "Dining"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["title"], "Updated dinner")
        self.assertEqual(response.data["description"], "With dessert")
        self.assertEqual(response.data["category"], "dining")
        expense.refresh_from_db()
        self.assertEqual(expense.title, "Updated dinner")
        self.assertEqual(expense.amount, Decimal("30.00"))
        self.assertEqual(expense.splits.count(), 2)

    def test_non_creator_member_cannot_modify_or_delete(self):
        expense = self.create_equal_expense(created_by=self.admin)
        self.auth(self.member)
        response = self.client.patch(
            detail_url(expense.id), {"title": "Hacked"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("creator", response.data["detail"])
        response = self.client.delete(detail_url(expense.id))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Expense.objects.filter(pk=expense.id).exists())

    def test_payer_who_is_not_creator_can_modify(self):
        expense = self.create_equal_expense(
            created_by=self.admin, paid_by=self.member.id
        )
        self.auth(self.member)
        response = self.client.patch(
            detail_url(expense.id), {"title": "Payer edit"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["title"], "Payer edit")

    def test_group_admin_can_modify_and_delete_others_expense(self):
        expense = self.create_equal_expense(created_by=self.member)
        self.auth(self.admin)
        response = self.client.patch(
            detail_url(expense.id), {"title": "Admin edit"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        response = self.client.delete(detail_url(expense.id))
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Expense.objects.filter(pk=expense.id).exists())

    def test_non_member_cannot_modify_or_delete(self):
        expense = self.create_equal_expense(created_by=self.admin)
        self.auth(self.outsider)
        self.assertEqual(
            self.client.patch(
                detail_url(expense.id), {"title": "Nope"}, format="json"
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.delete(detail_url(expense.id)).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertTrue(Expense.objects.filter(pk=expense.id).exists())

    def test_removed_member_cannot_modify(self):
        expense = self.make_expense(created_by=self.removed)
        self.auth(self.removed)
        response = self.client.patch(
            detail_url(expense.id), {"title": "Ghost"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_patch_amount_recalculates_equal_splits(self):
        expense = self.create_equal_expense(created_by=self.member)
        self.auth(self.member)
        response = self.client.patch(
            detail_url(expense.id), {"amount": "10.00"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["amount"], "10.00")
        self.assertEqual(
            sorted(s["amount"] for s in response.data["splits"]),
            ["5.00", "5.00"],
        )
        self.assertEqual(expense.splits.count(), 2)

    def test_patch_amount_recalculates_percentage_splits(self):
        expense = self.create_equal_expense(
            created_by=self.admin,
            amount="100.00",
            split_type="percentage",
            splits=[
                {"user_id": self.admin.id, "percentage": "60"},
                {"user_id": self.member.id, "percentage": "40"},
            ],
        )
        self.auth(self.admin)
        response = self.client.patch(
            detail_url(expense.id), {"amount": "50.00"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        shares = {s["userId"]: s["amount"] for s in response.data["splits"]}
        self.assertEqual(shares, {self.admin.id: "30.00", self.member.id: "20.00"})
        self.assertTrue(
            all(s["splitType"] == "percentage" for s in response.data["splits"])
        )

    def test_patch_amount_for_exact_split_requires_new_splits(self):
        expense = self.create_equal_expense(
            created_by=self.admin,
            amount="30.00",
            split_type="exact",
            splits=[
                {"user_id": self.admin.id, "amount": "20.00"},
                {"user_id": self.member.id, "amount": "10.00"},
            ],
        )
        self.auth(self.admin)
        response = self.client.patch(
            detail_url(expense.id), {"amount": "40.00"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("splits", response.data)
        expense.refresh_from_db()
        self.assertEqual(expense.amount, Decimal("30.00"))

        response = self.client.patch(
            detail_url(expense.id),
            {
                "amount": "40.00",
                "splits": [
                    {"user_id": self.admin.id, "amount": "25.00"},
                    {"user_id": self.member.id, "amount": "15.00"},
                ],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        shares = {s["userId"]: s["amount"] for s in response.data["splits"]}
        self.assertEqual(shares, {self.admin.id: "25.00", self.member.id: "15.00"})
        self.assertEqual(expense.splits.count(), 2)

    def test_patch_change_split_type_to_exact(self):
        expense = self.create_equal_expense(created_by=self.admin)
        self.auth(self.admin)
        response = self.client.patch(
            detail_url(expense.id),
            {
                "splitType": "exact",
                "splits": [
                    {"userId": self.admin.id, "amount": "25.00"},
                    {"userId": self.member.id, "amount": "5.00"},
                ],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["splitType"], "exact")
        self.assertTrue(all(s["splitType"] == "exact" for s in response.data["splits"]))
        shares = {s["userId"]: s["amount"] for s in response.data["splits"]}
        self.assertEqual(shares, {self.admin.id: "25.00", self.member.id: "5.00"})

    def test_patch_change_split_type_without_splits_from_equal_to_unequal_rejected(self):
        expense = self.create_equal_expense(created_by=self.admin)
        self.auth(self.admin)
        response = self.client.patch(
            detail_url(expense.id), {"splitType": "exact"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("splits", response.data)

    def test_patch_change_members_and_amount_together(self):
        expense = self.create_equal_expense(created_by=self.admin)
        self.auth(self.admin)
        response = self.client.patch(
            detail_url(expense.id),
            {
                "amount": "12.00",
                "splitType": "equal",
                "splits": [
                    {"userId": self.admin.id},
                    {"userId": self.member.id},
                    {"userId": self.member2.id},
                ],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(
            sorted(s["amount"] for s in response.data["splits"]),
            ["4.00", "4.00", "4.00"],
        )

    def test_patch_switching_percentage_to_exact_keeps_amounts(self):
        expense = self.create_equal_expense(
            created_by=self.admin,
            amount="30.00",
            split_type="percentage",
            splits=[
                {"user_id": self.admin.id, "percentage": "50"},
                {"user_id": self.member.id, "percentage": "50"},
            ],
        )
        self.auth(self.admin)
        response = self.client.patch(
            detail_url(expense.id),
            {
                "split_type": "exact",
                "splits": [
                    {"user_id": self.admin.id, "amount": "20.00"},
                    {"user_id": self.member.id, "amount": "10.00"},
                ],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["splitType"], "exact")
        shares = {s["userId"]: s["amount"] for s in response.data["splits"]}
        self.assertEqual(shares, {self.admin.id: "20.00", self.member.id: "10.00"})

    def test_patch_rejects_split_member_outside_group(self):
        expense = self.create_equal_expense(created_by=self.admin)
        self.auth(self.admin)
        response = self.client.patch(
            detail_url(expense.id),
            {
                "split_type": "equal",
                "splits": [
                    {"user_id": self.admin.id},
                    {"user_id": self.outsider.id},
                ],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("splits", response.data)
        self.assertEqual(expense.splits.count(), 2)

    def test_patch_rejects_non_member_payer(self):
        expense = self.create_equal_expense(created_by=self.admin)
        self.auth(self.admin)
        response = self.client.patch(
            detail_url(expense.id), {"paid_by": self.outsider.id}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("paid_by", response.data)
        expense.refresh_from_db()
        self.assertEqual(expense.paid_by, self.admin)

    def test_patch_can_change_payer_to_group_member(self):
        expense = self.create_equal_expense(created_by=self.admin)
        self.auth(self.admin)
        response = self.client.patch(
            detail_url(expense.id), {"paidBy": self.member.id}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["paidBy"], self.member.id)

    def test_patch_rejects_changing_group(self):
        expense = self.create_equal_expense(created_by=self.admin)
        self.auth(self.admin)
        response = self.client.patch(
            detail_url(expense.id), {"group": self.other_group.id}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("group", response.data)

    def test_patch_rejects_invalid_amount(self):
        expense = self.create_equal_expense(created_by=self.admin)
        self.auth(self.admin)
        response = self.client.patch(
            detail_url(expense.id), {"amount": "0"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("amount", response.data)

    def test_patch_rejects_unconfirmed_receipt(self):
        expense = self.create_equal_expense(created_by=self.admin)
        receipt = Receipt.objects.create(
            group=self.group,
            uploaded_by=self.admin,
            image="receipts/sample.png",
            is_confirmed=False,
        )
        self.auth(self.admin)
        response = self.client.patch(
            detail_url(expense.id), {"receiptId": receipt.id}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("receipt", response.data)

    def test_patch_can_clear_and_set_confirmed_receipt(self):
        expense = self.create_equal_expense(created_by=self.admin)
        receipt = Receipt.objects.create(
            group=self.group,
            uploaded_by=self.admin,
            image="receipts/sample.png",
            extracted_total=Decimal("30.00"),
            is_confirmed=True,
            confirmed_at=timezone.now(),
        )
        self.auth(self.admin)
        response = self.client.patch(
            detail_url(expense.id), {"receipt": receipt.id}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["receiptId"], receipt.id)
        response = self.client.patch(
            detail_url(expense.id), {"receipt": None}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertIsNone(response.data["receiptId"])

    def test_delete_expense_cascades_splits(self):
        expense = self.create_equal_expense(created_by=self.member)
        self.auth(self.member)
        response = self.client.delete(detail_url(expense.id))
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Expense.objects.filter(pk=expense.id).exists())
        self.assertEqual(ExpenseSplit.objects.filter(expense_id=expense.id).count(), 0)

    def test_delete_unknown_returns_404(self):
        self.auth(self.admin)
        self.assertEqual(
            self.client.delete(detail_url(999999)).status_code,
            status.HTTP_404_NOT_FOUND,
        )


class ExpenseModelTests(ExpenseAPITestBase):
    def test_split_type_property_reads_split_rows(self):
        expense = self.make_expense()
        self.assertIsNone(expense.split_type)
        ExpenseSplit.objects.create(
            expense=expense,
            user=self.admin,
            share_amount=Decimal("10.00"),
            split_type=SplitType.PERCENTAGE,
            percentage=Decimal("50"),
        )
        ExpenseSplit.objects.create(
            expense=expense,
            user=self.member,
            share_amount=Decimal("20.00"),
            split_type=SplitType.PERCENTAGE,
            percentage=Decimal("50"),
        )
        self.assertEqual(expense.split_type, SplitType.PERCENTAGE)
        self.assertIn("Dinner", str(expense))
        self.assertIn("expense", str(expense.splits.first()))

    def test_database_rejects_non_positive_amount(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.make_expense(amount=Decimal("0.00"))

    def test_database_rejects_duplicate_split_member(self):
        expense = self.make_expense()
        ExpenseSplit.objects.create(
            expense=expense, user=self.admin, share_amount=Decimal("15.00")
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ExpenseSplit.objects.create(
                    expense=expense, user=self.admin, share_amount=Decimal("15.00")
                )

    def test_database_rejects_negative_share(self):
        expense = self.make_expense()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ExpenseSplit.objects.create(
                    expense=expense, user=self.admin, share_amount=Decimal("-1.00")
                )

    def test_database_rejects_invalid_split_type(self):
        expense = self.make_expense()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ExpenseSplit.objects.create(
                    expense=expense,
                    user=self.admin,
                    share_amount=Decimal("1.00"),
                    split_type="weighted",
                )

    def test_database_rejects_percentage_out_of_range(self):
        expense = self.make_expense()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ExpenseSplit.objects.create(
                    expense=expense,
                    user=self.admin,
                    share_amount=Decimal("1.00"),
                    split_type=SplitType.PERCENTAGE,
                    percentage=Decimal("120"),
                )

    def test_build_splits_service_rejects_non_member(self):
        with self.assertRaises(ValidationError):
            services.build_splits(
                group=self.group,
                total="10.00",
                split_type="equal",
                entries=[{"user_id": self.outsider.id}],
            )
