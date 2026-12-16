"""
Tests for the settlements app (Task 4): balance calculation, transfer
optimisation, settlement recording workflow, validation, permissions, currency
handling, rounding edge cases and expense/history consistency.

Run with:
    python manage.py test apps.settlements -v 2

All tests use ``force_authenticate`` / test JWTs and Django's isolated test
database, so the configured PostgreSQL database is never touched.
"""

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from apps.expenses import services as expense_services
from apps.expenses.models import Expense
from apps.groups import services as group_services
from apps.groups.models import Group, GroupMember
from apps.settlements import services
from apps.settlements.models import Settlement

User = get_user_model()

PASSWORD = "StrongPass123!"

SUMMARY_URL = "/api/settlements/summary/"
BALANCES_URL = "/api/settlements/balances/"
SUGGESTIONS_URL = "/api/settlements/suggestions/"
RECORD_URL = "/api/settlements/record/"
HISTORY_URL = "/api/settlements/history/"


def detail_url(pk):
    return f"/api/settlements/{pk}/"


def complete_url(pk):
    return f"/api/settlements/{pk}/complete/"


def cancel_url(pk):
    return f"/api/settlements/{pk}/cancel/"


# ---------------------------------------------------------------------------
# Pure simplification tests
# ---------------------------------------------------------------------------


class SimplifyBalancesTests(TestCase):
    def test_empty_balances_return_no_transfers(self):
        self.assertEqual(services.simplify_balances({}), [])

    def test_zero_balances_are_ignored(self):
        self.assertEqual(
            services.simplify_balances(
                {1: Decimal("0.00"), 2: Decimal("0"), 3: Decimal("-0.00")}
            ),
            [],
        )

    def test_four_member_example_produces_expected_three_transfers(self):
        transfers = services.simplify_balances(
            {
                1: Decimal("1300.00"),  # Asha
                2: Decimal("100.00"),  # Ben
                3: Decimal("-300.00"),  # Cara
                4: Decimal("-1100.00"),  # Dev
            }
        )
        self.assertEqual(
            [
                (row["from_user_id"], row["to_user_id"], row["amount"])
                for row in transfers
            ],
            [
                (4, 1, Decimal("1100.00")),
                (3, 1, Decimal("200.00")),
                (3, 2, Decimal("100.00")),
            ],
        )

    def test_multiple_debtors_and_creditors_are_settled_with_at_most_n_minus_one(self):
        balances = {
            1: Decimal("-500.00"),
            2: Decimal("-300.00"),
            3: Decimal("-200.00"),
            4: Decimal("600.00"),
            5: Decimal("400.00"),
        }
        transfers = services.simplify_balances(balances)
        self.assertLessEqual(len(transfers), len(balances) - 1)
        # Every transfer is positive and all members end at exactly zero.
        net = {user_id: 0 for user_id in balances}
        for row in transfers:
            cents = services.to_cents(row["amount"])
            self.assertGreater(cents, 0)
            net[row["from_user_id"]] += cents
            net[row["to_user_id"]] -= cents
        for user_id, balance in balances.items():
            expected = services.to_cents(balance)
            # net movement equals balance (positive receiver, negative payer)
            self.assertEqual(-net[user_id], expected)

    def test_rounding_with_cents_never_loses_a_cent(self):
        transfers = services.simplify_balances(
            {
                1: Decimal("-0.01"),
                2: Decimal("-0.02"),
                3: Decimal("0.03"),
            }
        )
        self.assertEqual(sum(row["amount"] for row in transfers), Decimal("0.03"))
        self.assertEqual(len(transfers), 2)

    def test_single_creditor_and_single_debtor(self):
        transfers = services.simplify_balances(
            {1: Decimal("-12.34"), 2: Decimal("12.34")}
        )
        self.assertEqual(
            transfers,
            [{"from_user_id": 1, "to_user_id": 2, "amount": Decimal("12.34")}],
        )


# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------


class SettlementTestBase(APITestCase):
    def setUp(self):
        self.asha = self.make_user("asha@example.com", "Asha Rao")
        self.ben = self.make_user("ben@example.com", "Ben Patel")
        self.cara = self.make_user("cara@example.com", "Cara Silva")
        self.dev = self.make_user("dev@example.com", "Dev Kumar")
        self.outsider = self.make_user("eve@example.com", "Eve Outsider")
        self.users = [self.asha, self.ben, self.cara, self.dev]

    def make_user(self, email, full_name):
        return User.objects.create_user(
            email=email, password=PASSWORD, full_name=full_name
        )

    def make_group(self, creator=None, members=(), name="Goa Trip", currency="INR"):
        creator = creator or self.asha
        group = Group.objects.create(
            name=name, description="", currency=currency, created_by=creator
        )
        GroupMember.objects.create(
            group=group,
            user=creator,
            role=GroupMember.Role.ADMIN,
            is_active=True,
        )
        for member in members:
            GroupMember.objects.create(
                group=group,
                user=member,
                role=GroupMember.Role.MEMBER,
                is_active=True,
            )
        return group

    def make_four_member_group(self, name="Goa Trip", currency="INR"):
        return self.make_group(
            creator=self.asha,
            members=[self.ben, self.cara, self.dev],
            name=name,
            currency=currency,
        )

    def add_expense(
        self,
        group,
        payer,
        amount,
        splits,
        *,
        split_type="equal",
        title="Expense",
        expense_date=None,
    ):
        data = {
            "group": group,
            "title": title,
            "amount": Decimal(str(amount)),
            "paid_by": payer,
            "split_type": split_type,
            "splits": splits,
        }
        if expense_date is not None:
            data["expense_date"] = expense_date
        return expense_services.create_expense(user=payer, data=data)

    def equal_splits(self, users):
        return [{"user_id": user.id} for user in users]

    def add_four_member_example(self, group):
        """Asha 2400, Ben 1200, Cara 800 paid; equal 4-way split.

        Balances: Asha +1300, Ben +100, Cara -300, Dev -1100.
        """
        self.add_expense(
            group, self.asha, "2400.00", self.equal_splits(self.users), title="Hotel"
        )
        self.add_expense(
            group, self.ben, "1200.00", self.equal_splits(self.users), title="Food"
        )
        self.add_expense(
            group, self.cara, "800.00", self.equal_splits(self.users), title="Cab"
        )

    def act_as(self, user):
        self.client.force_authenticate(user=user)

    def set_currency(self, user, currency):
        user.settings.currency = currency
        user.settings.save(update_fields=["currency"])

    def record_payload(self, group, payer, receiver, amount, **extra):
        payload = {
            "group": group.id,
            "paid_by": payer.id,
            "paid_to": receiver.id,
            "amount": str(amount),
        }
        payload.update(extra)
        return payload

    def balances_map(self, group):
        ledger = services.build_group_ledger(group)
        return {
            row["user"].email: row["balance"] for row in ledger["rows"]
        }

    def suggestion_tuples(self, group):
        ledger = services.build_group_ledger(group)
        return [
            (row["from_user_id"], row["to_user_id"], row["amount"])
            for row in ledger["suggestions"]
        ]


# ---------------------------------------------------------------------------
# Model tests
# ---------------------------------------------------------------------------


class SettlementModelTests(SettlementTestBase):
    def test_defaults_and_str(self):
        group = self.make_four_member_group()
        settlement = Settlement.objects.create(
            group=group,
            paid_by=self.dev,
            paid_to=self.asha,
            amount=Decimal("500.00"),
            currency="INR",
        )
        self.assertEqual(settlement.status, Settlement.Status.PENDING)
        self.assertIsNone(settlement.paid_at)
        self.assertEqual(settlement.payment_method, "")
        self.assertEqual(settlement.note, "")
        self.assertIn("500.00", str(settlement))
        self.assertIn("pending", str(settlement))

    def test_database_constraints_reject_invalid_rows(self):
        group = self.make_four_member_group()
        invalid_rows = [
            # zero amount
            dict(group=group, paid_by=self.dev, paid_to=self.asha, amount=Decimal("0.00")),
            # negative amount
            dict(group=group, paid_by=self.dev, paid_to=self.asha, amount=Decimal("-1.00")),
            # payer == receiver
            dict(group=group, paid_by=self.dev, paid_to=self.dev, amount=Decimal("10.00")),
            # invalid status
            dict(
                group=group,
                paid_by=self.dev,
                paid_to=self.asha,
                amount=Decimal("10.00"),
                status="unknown",
            ),
        ]
        for kwargs in invalid_rows:
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(IntegrityError):
                    with transaction.atomic():
                        Settlement.objects.create(currency="INR", **kwargs)


# ---------------------------------------------------------------------------
# Balance engine tests (service level)
# ---------------------------------------------------------------------------


class BalanceCalculationTests(SettlementTestBase):
    def test_four_member_equal_split_example(self):
        group = self.make_four_member_group()
        self.add_four_member_example(group)

        ledger = services.build_group_ledger(group)
        rows = {row["user"].email: row for row in ledger["rows"]}

        self.assertEqual(rows[self.asha.email]["paid"], Decimal("2400.00"))
        self.assertEqual(rows[self.asha.email]["share"], Decimal("1100.00"))
        self.assertEqual(rows[self.asha.email]["balance"], Decimal("1300.00"))
        self.assertEqual(rows[self.asha.email]["status"], "receives")
        self.assertEqual(rows[self.ben.email]["balance"], Decimal("100.00"))
        self.assertEqual(rows[self.cara.email]["balance"], Decimal("-300.00"))
        self.assertEqual(rows[self.cara.email]["status"], "owes")
        self.assertEqual(rows[self.dev.email]["paid"], Decimal("0.00"))
        self.assertEqual(rows[self.dev.email]["share"], Decimal("1100.00"))
        self.assertEqual(rows[self.dev.email]["balance"], Decimal("-1100.00"))

        # Total debits equal total credits (sum of balances is zero).
        self.assertEqual(sum(ledger["balances"].values()), Decimal("0.00"))

        self.assertEqual(
            self.suggestion_tuples(group),
            [
                (self.dev.id, self.asha.id, Decimal("1100.00")),
                (self.cara.id, self.asha.id, Decimal("200.00")),
                (self.cara.id, self.ben.id, Decimal("100.00")),
            ],
        )

    def test_unequal_split_balances(self):
        group = self.make_four_member_group()
        self.add_expense(
            group,
            self.asha,
            "100.00",
            [
                {"user_id": self.ben.id, "amount": "70.00"},
                {"user_id": self.cara.id, "amount": "30.00"},
            ],
            split_type="unequal",
        )
        balances = self.balances_map(group)
        self.assertEqual(balances[self.asha.email], Decimal("100.00"))
        self.assertEqual(balances[self.ben.email], Decimal("-70.00"))
        self.assertEqual(balances[self.cara.email], Decimal("-30.00"))
        self.assertEqual(balances[self.dev.email], Decimal("0.00"))
        self.assertEqual(
            self.suggestion_tuples(group),
            [
                (self.ben.id, self.asha.id, Decimal("70.00")),
                (self.cara.id, self.asha.id, Decimal("30.00")),
            ],
        )

    def test_percentage_split_balances(self):
        group = self.make_four_member_group()
        self.add_expense(
            group,
            self.asha,
            "1000.00",
            [
                {"user_id": self.ben.id, "percentage": "60"},
                {"user_id": self.cara.id, "percentage": "40"},
            ],
            split_type="percentage",
        )
        balances = self.balances_map(group)
        self.assertEqual(balances[self.asha.email], Decimal("1000.00"))
        self.assertEqual(balances[self.ben.email], Decimal("-600.00"))
        self.assertEqual(balances[self.cara.email], Decimal("-400.00"))
        self.assertEqual(balances[self.dev.email], Decimal("0.00"))
        self.assertEqual(
            self.suggestion_tuples(group),
            [
                (self.ben.id, self.asha.id, Decimal("600.00")),
                (self.cara.id, self.asha.id, Decimal("400.00")),
            ],
        )

    def test_multiple_expenses_and_multiple_creditors(self):
        group = self.make_four_member_group()
        # Asha pays 900 split 3 ways (300 each): Asha +600, Ben -300, Cara -300, Dev -300
        self.add_expense(
            group,
            self.asha,
            "900.00",
            self.equal_splits([self.ben, self.cara, self.dev]),
            title="Resort",
        )
        # Ben pays 600 split 4 ways (150 each): Asha -150, Ben +450, Cara -150, Dev -150
        self.add_expense(
            group,
            self.ben,
            "600.00",
            self.equal_splits(self.users),
            title="Dinner",
        )
        # Cara pays 300 split between Cara and Dev (150 each): Cara +150, Dev -150
        self.add_expense(
            group,
            self.cara,
            "300.00",
            self.equal_splits([self.cara, self.dev]),
            title="Taxi",
        )

        balances = self.balances_map(group)
        self.assertEqual(balances[self.asha.email], Decimal("750.00"))
        self.assertEqual(balances[self.ben.email], Decimal("150.00"))
        self.assertEqual(balances[self.cara.email], Decimal("-300.00"))
        self.assertEqual(balances[self.dev.email], Decimal("-600.00"))
        self.assertEqual(sum(balances.values()), Decimal("0.00"))
        self.assertEqual(
            self.suggestion_tuples(group),
            [
                (self.dev.id, self.asha.id, Decimal("600.00")),
                (self.cara.id, self.asha.id, Decimal("150.00")),
                (self.cara.id, self.ben.id, Decimal("150.00")),
            ],
        )

    def test_equal_split_rounding_edge_case_distributes_leftover_cent(self):
        group = self.make_four_member_group()
        self.add_expense(
            group,
            self.asha,
            "10.00",
            self.equal_splits([self.asha, self.ben, self.cara]),
            title="Snack",
        )
        ledger = services.build_group_ledger(group)
        rows = {row["user"].email: row for row in ledger["rows"]}
        self.assertEqual(rows[self.asha.email]["share"], Decimal("3.34"))
        self.assertEqual(rows[self.ben.email]["share"], Decimal("3.33"))
        self.assertEqual(rows[self.cara.email]["share"], Decimal("3.33"))
        self.assertEqual(rows[self.asha.email]["balance"], Decimal("6.66"))
        self.assertEqual(rows[self.ben.email]["balance"], Decimal("-3.33"))
        self.assertEqual(rows[self.cara.email]["balance"], Decimal("-3.33"))
        self.assertEqual(rows[self.dev.email]["balance"], Decimal("0.00"))
        self.assertEqual(
            self.suggestion_tuples(group),
            [
                (self.ben.id, self.asha.id, Decimal("3.33")),
                (self.cara.id, self.asha.id, Decimal("3.33")),
            ],
        )

    def test_percentage_rounding_keeps_balances_at_zero_sum(self):
        group = self.make_four_member_group()
        self.add_expense(
            group,
            self.asha,
            "100.00",
            [
                {"user_id": self.ben.id, "percentage": "33.3333"},
                {"user_id": self.cara.id, "percentage": "33.3333"},
                {"user_id": self.dev.id, "percentage": "33.3334"},
            ],
            split_type="percentage",
        )
        balances = self.balances_map(group)
        self.assertEqual(sum(balances.values()), Decimal("0.00"))
        self.assertEqual(sum(-value for value in balances.values() if value < 0), Decimal("100.00"))

        # simplify_balances expects user_id keys, not email keys
        ledger = services.build_group_ledger(group)
        balances_by_id = ledger["balances"]
        transfers = services.simplify_balances(balances_by_id)
        self.assertEqual(sum(row["amount"] for row in transfers), Decimal("100.00"))
        self.assertLessEqual(len(transfers), 3)

    def test_one_cent_expense_settles_to_zero_for_other_participants(self):
        group = self.make_four_member_group()
        self.add_expense(
            group,
            self.asha,
            "0.01",
            self.equal_splits([self.asha, self.ben, self.cara]),
            title="Rounding",
        )
        balances = self.balances_map(group)
        self.assertTrue(all(value == Decimal("0.00") for value in balances.values()))
        ledger = services.build_group_ledger(group)
        self.assertTrue(ledger["is_settled"])
        self.assertEqual(ledger["suggestions"], [])

    def test_completed_settlements_update_balances_and_suggestions(self):
        group = self.make_four_member_group()
        self.add_four_member_example(group)

        self.act_as(self.dev)
        response = self.client.post(
            RECORD_URL,
            {"group": group.id, "paid_to": self.asha.id, "amount": "500.00"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["status"], "completed")

        balances = self.balances_map(group)
        self.assertEqual(balances[self.dev.email], Decimal("-600.00"))
        self.assertEqual(balances[self.asha.email], Decimal("800.00"))
        self.assertEqual(balances[self.ben.email], Decimal("100.00"))
        self.assertEqual(balances[self.cara.email], Decimal("-300.00"))
        self.assertEqual(
            self.suggestion_tuples(group),
            [
                (self.dev.id, self.asha.id, Decimal("600.00")),
                (self.cara.id, self.asha.id, Decimal("200.00")),
                (self.cara.id, self.ben.id, Decimal("100.00")),
            ],
        )

    def test_pending_and_cancelled_settlements_do_not_change_balances(self):
        group = self.make_four_member_group()
        self.add_four_member_example(group)

        pending = Settlement.objects.create(
            group=group,
            paid_by=self.dev,
            paid_to=self.asha,
            amount=Decimal("500.00"),
            currency="INR",
            status=Settlement.Status.PENDING,
        )
        Settlement.objects.create(
            group=group,
            paid_by=self.dev,
            paid_to=self.asha,
            amount=Decimal("400.00"),
            currency="INR",
            status=Settlement.Status.CANCELLED,
        )
        balances = self.balances_map(group)
        self.assertEqual(balances[self.dev.email], Decimal("-1100.00"))
        self.assertEqual(balances[self.asha.email], Decimal("1300.00"))

        # Completing the pending one now counts.
        self.act_as(self.asha)
        completed = self.client.post(complete_url(pending.id), {}, format="json")
        self.assertEqual(completed.status_code, status.HTTP_200_OK, completed.data)
        balances = self.balances_map(group)
        self.assertEqual(balances[self.dev.email], Decimal("-600.00"))
        self.assertEqual(balances[self.asha.email], Decimal("800.00"))


# ---------------------------------------------------------------------------
# API read endpoint tests
# ---------------------------------------------------------------------------


class SettlementReadAPITests(SettlementTestBase):
    def setUp(self):
        super().setUp()
        self.group = self.make_four_member_group()
        self.add_four_member_example(self.group)
        self.set_currency(self.asha, "INR")
        self.set_currency(self.dev, "INR")

    def test_endpoints_require_authentication(self):
        self.client.force_authenticate(user=None)
        for method, url in [
            ("get", SUMMARY_URL),
            ("get", BALANCES_URL),
            ("get", SUGGESTIONS_URL),
            ("get", HISTORY_URL),
            ("post", RECORD_URL),
            ("get", detail_url(1)),
            ("post", complete_url(1)),
            ("post", cancel_url(1)),
        ]:
            with self.subTest(method=method, url=url):
                response = getattr(self.client, method)(url, {}, format="json")
                self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_jwt_authentication_works(self):
        client = APIClient()
        token = str(RefreshToken.for_user(self.asha).access_token)
        response = client.get(
            SUMMARY_URL,
            {"group": self.group.id},
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["totalOwed"], "1300.00")

    def test_summary_for_group(self):
        self.act_as(self.asha)
        response = self.client.get(SUMMARY_URL, {"group": self.group.id})
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        data = response.data
        self.assertEqual(data["group"], self.group.id)
        self.assertEqual(data["groupId"], self.group.id)
        self.assertEqual(data["group_name"], "Goa Trip")
        self.assertEqual(data["currency"], "INR")
        self.assertEqual(data["total_owed"], "1300.00")
        self.assertEqual(data["totalOwed"], "1300.00")
        self.assertEqual(data["total_owes"], "0.00")
        self.assertEqual(data["totalOwes"], "0.00")
        self.assertEqual(data["net_balance"], "1300.00")
        self.assertEqual(data["netBalance"], "1300.00")
        self.assertEqual(data["owed_by_count"], 2)  # Dev and Cara
        self.assertEqual(data["owedByCount"], 2)
        self.assertEqual(data["owes_to_count"], 0)
        self.assertEqual(data["group_count"], 1)
        self.assertEqual(data["total_groups"], 1)

    def test_summary_for_debtor_and_zero_balance_member(self):
        self.act_as(self.dev)
        response = self.client.get(SUMMARY_URL, {"groupId": self.group.id})
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["totalOwed"], "0.00")
        self.assertEqual(response.data["totalOwes"], "1100.00")
        self.assertEqual(response.data["netBalance"], "-1100.00")
        self.assertEqual(response.data["owesToCount"], 1)
        self.assertEqual(response.data["owedByCount"], 0)

    def test_summary_without_group_uses_preferred_currency_and_separates_currencies(self):
        # Second group in USD where Asha is owed 50.
        usd_group = self.make_group(
            creator=self.asha,
            members=[self.ben],
            name="Flatmates",
            currency="USD",
        )
        self.add_expense(
            usd_group,
            self.asha,
            "100.00",
            self.equal_splits([self.asha, self.ben]),
            title="Groceries",
        )

        self.act_as(self.asha)
        response = self.client.get(SUMMARY_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        data = response.data
        self.assertEqual(data["currency"], "INR")
        self.assertEqual(data["totalOwed"], "1300.00")
        self.assertEqual(data["netBalance"], "1300.00")
        self.assertEqual(data["total_groups"], 2)
        self.assertEqual(set(data["by_currency"].keys()), {"INR", "USD"})
        self.assertEqual(data["by_currency"]["INR"]["totalOwed"], "1300.00")
        self.assertEqual(data["by_currency"]["INR"]["totalExpenses"], "4400.00")
        self.assertEqual(data["by_currency"]["USD"]["totalOwed"], "50.00")
        self.assertEqual(data["by_currency"]["USD"]["totalExpenses"], "100.00")
        self.assertEqual(data["byCurrency"]["USD"]["netBalance"], "50.00")
        self.assertEqual(len(data["currencies"]), 2)
        # Total expenses / owed are never summed across currencies.
        self.assertNotEqual(data["totalOwed"], "1350.00")

        self.set_currency(self.asha, "USD")
        usd_summary = self.client.get(SUMMARY_URL)
        self.assertEqual(usd_summary.status_code, status.HTTP_200_OK)
        self.assertEqual(usd_summary.data["currency"], "USD")
        self.assertEqual(usd_summary.data["totalOwed"], "50.00")
        self.assertEqual(usd_summary.data["totalExpenses"], "100.00")

    def test_balances_endpoint_group_scoped_and_all_groups(self):
        self.act_as(self.asha)
        response = self.client.get(BALANCES_URL, {"group": self.group.id})
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        data = response.data
        self.assertEqual(data["group"], self.group.id)
        self.assertEqual(data["currency"], "INR")
        self.assertFalse(data["is_settled"])
        self.assertEqual(data["my_balance"], "1300.00")
        self.assertEqual(data["total_owed"], "1300.00")
        self.assertEqual(len(data["balances"]), 4)

        rows = {row["user"]["email"]: row for row in data["balances"]}
        self.assertEqual(rows["asha@example.com"]["paid"], "2400.00")
        self.assertEqual(rows["asha@example.com"]["share"], "1100.00")
        self.assertEqual(rows["asha@example.com"]["balance"], "1300.00")
        self.assertEqual(rows["asha@example.com"]["status"], "receives")
        self.assertEqual(rows["asha@example.com"]["currency"], "INR")
        self.assertEqual(rows["ben@example.com"]["balance"], "100.00")
        self.assertEqual(rows["cara@example.com"]["balance"], "-300.00")
        self.assertEqual(rows["cara@example.com"]["status"], "owes")
        self.assertEqual(rows["dev@example.com"]["paid"], "0.00")
        self.assertEqual(rows["dev@example.com"]["share"], "1100.00")
        self.assertEqual(rows["dev@example.com"]["balance"], "-1100.00")
        self.assertEqual(rows["dev@example.com"]["status"], "owes")
        self.assertEqual(rows["dev@example.com"]["userId"], self.dev.id)

        all_groups = self.client.get(BALANCES_URL)
        self.assertEqual(all_groups.status_code, status.HTTP_200_OK)
        self.assertEqual(len(all_groups.data["groups"]), 1)
        self.assertEqual(all_groups.data["groups"][0]["group"], self.group.id)

    def test_suggestions_endpoint_returns_optimised_transfers_without_recording_them(self):
        self.act_as(self.asha)
        response = self.client.get(SUGGESTIONS_URL, {"group": self.group.id})
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        data = response.data
        self.assertEqual(data["group"], self.group.id)
        self.assertEqual(data["currency"], "INR")
        self.assertEqual(data["count"], 3)
        self.assertEqual(len(data["suggestions"]), 3)
        self.assertEqual(data["suggestions"], data["transfers"])
        self.assertFalse(data["is_settled"])

        tuples = [
            (row["from"]["id"], row["to"]["id"], row["amount"])
            for row in data["suggestions"]
        ]
        self.assertEqual(
            tuples,
            [
                (self.dev.id, self.asha.id, "1100.00"),
                (self.cara.id, self.asha.id, "200.00"),
                (self.cara.id, self.ben.id, "100.00"),
            ],
        )
        first = data["suggestions"][0]
        self.assertEqual(first["fromUserId"], self.dev.id)
        self.assertEqual(first["toUserId"], self.asha.id)
        self.assertEqual(first["from_user"]["email"], "dev@example.com")
        self.assertEqual(first["to_user"]["email"], "asha@example.com")

        # Suggestions are not payments: no Settlement rows and balances unchanged.
        self.assertEqual(Settlement.objects.count(), 0)
        balances = self.balances_map(self.group)
        self.assertEqual(balances[self.dev.email], Decimal("-1100.00"))
        self.assertEqual(balances[self.asha.email], Decimal("1300.00"))

        all_groups = self.client.get(SUGGESTIONS_URL)
        self.assertEqual(all_groups.status_code, status.HTTP_200_OK)
        self.assertEqual(len(all_groups.data["groups"]), 1)
        self.assertEqual(all_groups.data["groups"][0]["count"], 3)

    def test_group_filter_permissions_and_validation(self):
        self.act_as(self.asha)
        self.assertEqual(
            self.client.get(SUMMARY_URL, {"group": 999999}).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.get(BALANCES_URL, {"group": "abc"}).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.get(SUGGESTIONS_URL, {"group": "abc"}).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Outsiders cannot see group data (404 hides existence).
        self.act_as(self.outsider)
        for url in (SUMMARY_URL, BALANCES_URL, SUGGESTIONS_URL, HISTORY_URL):
            with self.subTest(url=url):
                response = self.client.get(url, {"group": self.group.id})
                self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

        # A removed member also loses access to the group-scoped endpoints.
        self.act_as(self.asha)
        group_services.remove_group_member(group=self.group, target_user_id=self.cara.id)
        self.act_as(self.cara)
        self.assertEqual(
            self.client.get(BALANCES_URL, {"group": self.group.id}).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(self.client.get(SUMMARY_URL).data["total_groups"], 0)


# ---------------------------------------------------------------------------
# API write endpoint tests
# ---------------------------------------------------------------------------


class SettlementRecordAPITests(SettlementTestBase):
    def setUp(self):
        super().setUp()
        self.group = self.make_four_member_group()
        self.add_four_member_example(self.group)

    def test_payer_records_completed_payment_and_reduces_balances(self):
        self.act_as(self.dev)
        response = self.client.post(
            RECORD_URL,
            {
                "group": self.group.id,
                "paid_to": self.asha.id,
                "amount": "500.00",
                "payment_method": "upi",
                "note": "  partial payment  ",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        data = response.data
        self.assertEqual(data["group"], self.group.id)
        self.assertEqual(data["groupId"], self.group.id)
        self.assertEqual(data["groupName"], "Goa Trip")
        self.assertEqual(data["paid_by"], self.dev.id)
        self.assertEqual(data["paidBy"], self.dev.id)
        self.assertEqual(data["paid_to"], self.asha.id)
        self.assertEqual(data["paidTo"], self.asha.id)
        self.assertEqual(data["from"]["id"], self.dev.id)
        self.assertEqual(data["to"]["id"], self.asha.id)
        self.assertEqual(data["amount"], "500.00")
        self.assertEqual(data["currency"], "INR")
        self.assertEqual(data["status"], "completed")
        self.assertEqual(data["payment_method"], "upi")
        self.assertEqual(data["paymentMethod"], "upi")
        self.assertEqual(data["note"], "partial payment")
        self.assertIsNotNone(data["paid_at"])
        self.assertIsNotNone(data["createdAt"])

        self.assertEqual(Settlement.objects.count(), 1)
        settlement = Settlement.objects.get()
        self.assertEqual(settlement.status, Settlement.Status.COMPLETED)
        self.assertIsNotNone(settlement.paid_at)

        balances = self.balances_map(self.group)
        self.assertEqual(balances[self.dev.email], Decimal("-600.00"))
        self.assertEqual(balances[self.asha.email], Decimal("800.00"))

    def test_frontend_camel_case_payload_is_accepted(self):
        # CreateSettlementPayload: {groupId, toUserId, amount, currency}
        self.act_as(self.cara)
        response = self.client.post(
            RECORD_URL,
            {
                "groupId": self.group.id,
                "toUserId": self.asha.id,
                "amount": 200,
                "currency": "inr",
                "paymentMethod": "cash",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["paid_by"], self.cara.id)
        self.assertEqual(response.data["paid_to"], self.asha.id)
        self.assertEqual(response.data["currency"], "INR")
        self.assertEqual(response.data["status"], "completed")
        self.assertEqual(response.data["payment_method"], "cash")

        balances = self.balances_map(self.group)
        self.assertEqual(balances[self.cara.email], Decimal("-100.00"))
        self.assertEqual(balances[self.asha.email], Decimal("1100.00"))

    def test_partial_payments_until_group_is_fully_settled(self):
        self.act_as(self.dev)
        r1 = self.client.post(
            RECORD_URL,
            {"group": self.group.id, "paid_to": self.asha.id, "amount": "1100.00"},
            format="json",
        )
        self.assertEqual(r1.status_code, status.HTTP_201_CREATED, r1.data)
        self.assertEqual(
            self.suggestion_tuples(self.group),
            [
                (self.cara.id, self.asha.id, Decimal("200.00")),
                (self.cara.id, self.ben.id, Decimal("100.00")),
            ],
        )

        self.act_as(self.cara)
        r2 = self.client.post(
            RECORD_URL,
            {"group": self.group.id, "paid_to": self.asha.id, "amount": "200.00"},
            format="json",
        )
        self.assertEqual(r2.status_code, status.HTTP_201_CREATED, r2.data)
        self.assertEqual(
            self.suggestion_tuples(self.group),
            [(self.cara.id, self.ben.id, Decimal("100.00"))],
        )

        r3 = self.client.post(
            RECORD_URL,
            {"group": self.group.id, "paid_to": self.ben.id, "amount": "100.00"},
            format="json",
        )
        self.assertEqual(r3.status_code, status.HTTP_201_CREATED, r3.data)

        ledger = services.build_group_ledger(self.group)
        self.assertTrue(ledger["is_settled"])
        self.assertEqual(ledger["suggestions"], [])
        self.assertTrue(
            all(value == Decimal("0.00") for value in ledger["balances"].values())
        )
        self.assertTrue(
            all(row["status"] == "settled" for row in ledger["rows"])
        )

        self.act_as(self.asha)
        summary = self.client.get(SUMMARY_URL, {"group": self.group.id}).data
        self.assertEqual(summary["totalOwed"], "0.00")
        self.assertEqual(summary["totalOwes"], "0.00")
        self.assertEqual(summary["netBalance"], "0.00")

        balances_payload = self.client.get(
            BALANCES_URL, {"group": self.group.id}
        ).data
        self.assertTrue(balances_payload["is_settled"])
        self.assertEqual(balances_payload["suggestions"], [])

        # Further payments are rejected: nothing is outstanding.
        self.act_as(self.dev)
        extra = self.client.post(
            RECORD_URL,
            {"group": self.group.id, "paid_to": self.asha.id, "amount": "1.00"},
            format="json",
        )
        self.assertEqual(extra.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("amount", extra.data)
        self.assertEqual(Settlement.objects.count(), 3)

    def test_overpayment_and_validation_errors(self):
        self.act_as(self.dev)

        cases = [
            # 0.01 over outstanding Dev -> Asha (1100.00)
            ({"group": self.group.id, "paid_to": self.asha.id, "amount": "1100.01"}, "amount"),
            # Asha is a creditor (+1300), not a debtor -> cannot pay anyone
            ({"group": self.group.id, "paid_by": self.asha.id, "paid_to": self.ben.id, "amount": "10.00"}, "amount"),
            # Dev -> Ben outstanding is only 100.00 (limited by Ben's credit)
            ({"group": self.group.id, "paid_to": self.ben.id, "amount": "100.01"}, "amount"),
            ({"group": self.group.id, "paid_to": self.asha.id, "amount": "0"}, "amount"),
            ({"group": self.group.id, "paid_to": self.asha.id, "amount": "-5.00"}, "amount"),
            ({"group": self.group.id, "paid_to": self.asha.id, "amount": "10.005"}, "amount"),
            ({"group": self.group.id, "paid_to": self.asha.id, "amount": "abc"}, "amount"),
            ({"group": self.group.id, "amount": "10.00"}, "paid_to"),
            ({"group": self.group.id, "paid_to": 999999, "amount": "10.00"}, "paid_to"),
            ({"group": 999999, "paid_to": self.asha.id, "amount": "10.00"}, "group"),
            ({"group": self.group.id, "paid_to": self.asha.id, "amount": "10.00", "status": "cancelled"}, "status"),
            ({"group": self.group.id, "paid_to": self.asha.id, "amount": "10.00", "status": "done"}, "status"),
        ]
        for payload, field in cases:
            with self.subTest(payload=payload):
                response = self.client.post(RECORD_URL, payload, format="json")
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST, response.data)
                self.assertIn(field, response.data)
        self.assertEqual(Settlement.objects.count(), 0)

        # Dev -> Ben exactly 100.00 is allowed (Ben's credit is 100.00).
        ok = self.client.post(
            RECORD_URL,
            {"group": self.group.id, "paid_to": self.ben.id, "amount": "100.00"},
            format="json",
        )
        self.assertEqual(ok.status_code, status.HTTP_201_CREATED, ok.data)
        balances = self.balances_map(self.group)
        self.assertEqual(balances[self.ben.email], Decimal("0.00"))
        self.assertEqual(balances[self.dev.email], Decimal("-1000.00"))
        self.assertEqual(balances[self.asha.email], Decimal("1300.00"))
        self.assertEqual(balances[self.cara.email], Decimal("-300.00"))

    def test_payer_and_receiver_must_be_different(self):
        self.act_as(self.dev)
        same = self.client.post(
            RECORD_URL,
            {"group": self.group.id, "paid_to": self.dev.id, "amount": "10.00"},
            format="json",
        )
        self.assertEqual(same.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("paid_to", same.data)

        # Third-party recording where payer == receiver.
        self.act_as(self.asha)
        same_other = self.client.post(
            RECORD_URL,
            {
                "group": self.group.id,
                "paid_by": self.dev.id,
                "paid_to": self.dev.id,
                "amount": "10.00",
            },
            format="json",
        )
        self.assertEqual(same_other.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("paid_to", same_other.data)

    def test_currency_validation_and_group_currency_default(self):
        self.act_as(self.dev)
        for currency in ("USD", "EUR", "ZZZ"):
            with self.subTest(currency=currency):
                response = self.client.post(
                    RECORD_URL,
                    {
                        "group": self.group.id,
                        "paid_to": self.asha.id,
                        "amount": "10.00",
                        "currency": currency,
                    },
                    format="json",
                )
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("currency", response.data)
        self.assertEqual(Settlement.objects.count(), 0)

        # Lowercase group currency is accepted; omitted currency defaults to group.
        ok = self.client.post(
            RECORD_URL,
            {
                "group": self.group.id,
                "paid_to": self.asha.id,
                "amount": "10.00",
                "currency": "inr",
            },
            format="json",
        )
        self.assertEqual(ok.status_code, status.HTTP_201_CREATED, ok.data)
        self.assertEqual(ok.data["currency"], "INR")

        default_currency = self.client.post(
            RECORD_URL,
            {"group": self.group.id, "paid_to": self.asha.id, "amount": "10.00"},
            format="json",
        )
        self.assertEqual(default_currency.status_code, status.HTTP_201_CREATED, default_currency.data)
        self.assertEqual(default_currency.data["currency"], "INR")

    def test_cross_group_restrictions(self):
        # Outsider caller cannot record in this group.
        self.act_as(self.outsider)
        response = self.client.post(
            RECORD_URL,
            {
                "group": self.group.id,
                "paid_by": self.dev.id,
                "paid_to": self.asha.id,
                "amount": "10.00",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("detail", response.data)
        self.assertEqual(Settlement.objects.count(), 0)

        # Payer or receiver not an active member of the settlement's group.
        self.act_as(self.dev)
        bad_receiver = self.client.post(
            RECORD_URL,
            {"group": self.group.id, "paid_to": self.outsider.id, "amount": "10.00"},
            format="json",
        )
        self.assertEqual(bad_receiver.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("paid_to", bad_receiver.data)

        bad_payer = self.client.post(
            RECORD_URL,
            {
                "group": self.group.id,
                "paid_by": self.outsider.id,
                "paid_to": self.asha.id,
                "amount": "10.00",
            },
            format="json",
        )
        self.assertEqual(bad_payer.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("paid_by", bad_payer.data)
        self.assertEqual(Settlement.objects.count(), 0)

        # Settlement in a different group is invisible to non-members and history
        # queries are scoped to active memberships.
        other_group = self.make_group(
            creator=self.dev,
            members=[self.cara],
            name="Office",
            currency="USD",
        )
        self.add_expense(
            other_group,
            self.dev,
            "50.00",
            [
                {"user_id": self.cara.id, "amount": "50.00"},
                {"user_id": self.dev.id, "amount": "0.00"},
            ],
            split_type="exact",
            title="Stationery",
        )
        self.act_as(self.cara)
        created = self.client.post(
            RECORD_URL,
            {"group": other_group.id, "paid_to": self.dev.id, "amount": "20.00"},
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        settlement_id = created.data["id"]

        self.act_as(self.asha)
        self.assertEqual(
            self.client.get(detail_url(settlement_id)).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.post(complete_url(settlement_id), {}, format="json").status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.post(cancel_url(settlement_id), {}, format="json").status_code,
            status.HTTP_404_NOT_FOUND,
        )
        history = self.client.get(HISTORY_URL)
        self.assertEqual(history.status_code, status.HTTP_200_OK)
        self.assertEqual(history.data, [])
        self.assertEqual(
            self.client.get(HISTORY_URL, {"group": other_group.id}).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        # Asha cannot record using another group where she is not a member.
        cross = self.client.post(
            RECORD_URL,
            {
                "group": other_group.id,
                "paid_by": self.cara.id,
                "paid_to": self.dev.id,
                "amount": "10.00",
            },
            format="json",
        )
        self.assertEqual(cross.status_code, status.HTTP_403_FORBIDDEN)

        # Removed member: loses read access to settlements in the group they were removed from.
        # Create a settlement in the main group (self.group) first.
        self.act_as(self.dev)
        main_settlement = self.client.post(
            RECORD_URL,
            {"group": self.group.id, "paid_to": self.asha.id, "amount": "100.00"},
            format="json",
        ).data
        main_settlement_id = main_settlement["id"]
        group_services.remove_group_member(group=self.group, target_user_id=self.cara.id)
        self.act_as(self.cara)
        removed_read = self.client.get(detail_url(main_settlement_id))
        self.assertEqual(removed_read.status_code, status.HTTP_404_NOT_FOUND)
        # Cara can no longer record in the group she was removed from.
        removed_record = self.client.post(
            RECORD_URL,
            {"group": self.group.id, "paid_to": self.asha.id, "amount": "10.00"},
            format="json",
        )
        self.assertEqual(removed_record.status_code, status.HTTP_403_FORBIDDEN)
        # Cara CAN still access the other_group where she is still a member.
        other_detail = self.client.get(detail_url(settlement_id))
        self.assertEqual(other_detail.status_code, status.HTTP_200_OK, other_detail.data)
        self.act_as(self.dev)
        inactive_receiver = self.client.post(
            RECORD_URL,
            {"group": self.group.id, "paid_to": self.cara.id, "amount": "10.00"},
            format="json",
        )
        self.assertEqual(inactive_receiver.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("paid_to", inactive_receiver.data)

    def test_third_party_record_is_pending_and_requires_completion_workflow(self):
        # Asha (creditor) records that Dev paid her 300 -> pending by default.
        self.act_as(self.asha)
        response = self.client.post(
            RECORD_URL,
            {
                "group": self.group.id,
                "paid_by": self.dev.id,
                "paid_to": self.asha.id,
                "amount": "300.00",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["status"], "pending")
        self.assertIsNone(response.data["paid_at"])
        settlement_id = response.data["id"]

        # Pending does not reduce balances or suggestions.
        balances = self.balances_map(self.group)
        self.assertEqual(balances[self.dev.email], Decimal("-1100.00"))
        self.assertEqual(balances[self.asha.email], Decimal("1300.00"))
        self.assertEqual(len(self.suggestion_tuples(self.group)), 3)

        # Unrelated member cannot complete or cancel.
        self.act_as(self.ben)
        self.assertEqual(
            self.client.post(complete_url(settlement_id), {}, format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(cancel_url(settlement_id), {}, format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Payer completes; balances now reflect the payment.
        self.act_as(self.dev)
        completed = self.client.post(complete_url(settlement_id), {}, format="json")
        self.assertEqual(completed.status_code, status.HTTP_200_OK, completed.data)
        self.assertEqual(completed.data["status"], "completed")
        self.assertIsNotNone(completed.data["paid_at"])

        balances = self.balances_map(self.group)
        self.assertEqual(balances[self.dev.email], Decimal("-800.00"))
        self.assertEqual(balances[self.asha.email], Decimal("1000.00"))

    def test_unrelated_member_cannot_record_completed_settlement_for_others(self):
        self.act_as(self.ben)  # neither payer, receiver, nor admin
        response = self.client.post(
            RECORD_URL,
            {
                "group": self.group.id,
                "paid_by": self.dev.id,
                "paid_to": self.asha.id,
                "amount": "100.00",
                "status": "completed",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Settlement.objects.count(), 0)

        # Same member may record it as pending.
        pending = self.client.post(
            RECORD_URL,
            {
                "group": self.group.id,
                "paid_by": self.dev.id,
                "paid_to": self.asha.id,
                "amount": "100.00",
            },
            format="json",
        )
        self.assertEqual(pending.status_code, status.HTTP_201_CREATED, pending.data)
        self.assertEqual(pending.data["status"], "pending")

    def test_cancel_workflow_and_invalid_transitions(self):
        self.act_as(self.asha)
        pending = self.client.post(
            RECORD_URL,
            {
                "group": self.group.id,
                "paid_by": self.dev.id,
                "paid_to": self.asha.id,
                "amount": "400.00",
            },
            format="json",
        ).data
        self.assertEqual(pending["status"], "pending")

        cancelled = self.client.post(cancel_url(pending["id"]), {}, format="json")
        self.assertEqual(cancelled.status_code, status.HTTP_200_OK, cancelled.data)
        self.assertEqual(cancelled.data["status"], "cancelled")
        self.assertIsNone(cancelled.data["paid_at"])

        # Cancelled settlements are ignored and cannot be completed.
        balances = self.balances_map(self.group)
        self.assertEqual(balances[self.dev.email], Decimal("-1100.00"))
        self.assertEqual(
            self.client.post(complete_url(pending["id"]), {}, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post(cancel_url(pending["id"]), {}, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Completed settlements cannot be cancelled or completed again.
        self.act_as(self.dev)
        completed = self.client.post(
            RECORD_URL,
            {"group": self.group.id, "paid_to": self.asha.id, "amount": "100.00"},
            format="json",
        ).data
        self.assertEqual(
            self.client.post(cancel_url(completed["id"]), {}, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post(complete_url(completed["id"]), {}, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            Settlement.objects.get(pk=completed["id"]).status,
            Settlement.Status.COMPLETED,
        )

    def test_stale_pending_settlement_cannot_be_completed_past_outstanding_debt(self):
        self.act_as(self.asha)
        first = self.client.post(
            RECORD_URL,
            {
                "group": self.group.id,
                "paid_by": self.dev.id,
                "paid_to": self.asha.id,
                "amount": "700.00",
            },
            format="json",
        ).data
        second = self.client.post(
            RECORD_URL,
            {
                "group": self.group.id,
                "paid_by": self.dev.id,
                "paid_to": self.asha.id,
                "amount": "700.00",
            },
            format="json",
        ).data

        self.act_as(self.dev)
        first_done = self.client.post(complete_url(first["id"]), {}, format="json")
        self.assertEqual(first_done.status_code, status.HTTP_200_OK, first_done.data)

        # Dev -> Asha outstanding is now 400.00; the 700.00 pending cannot complete.
        second_done = self.client.post(complete_url(second["id"]), {}, format="json")
        self.assertEqual(second_done.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("amount", second_done.data)

        balances = self.balances_map(self.group)
        self.assertEqual(balances[self.dev.email], Decimal("-400.00"))
        self.assertEqual(balances[self.asha.email], Decimal("600.00"))
        self.assertEqual(
            Settlement.objects.get(pk=second["id"]).status,
            Settlement.Status.PENDING,
        )

    def test_admin_can_complete_pending_on_behalf_of_members(self):
        self.act_as(self.asha)
        pending = self.client.post(
            RECORD_URL,
            {
                "group": self.group.id,
                "paid_by": self.dev.id,
                "paid_to": self.asha.id,
                "amount": "250.00",
            },
            format="json",
        ).data
        done = self.client.post(complete_url(pending["id"]), {}, format="json")
        self.assertEqual(done.status_code, status.HTTP_200_OK, done.data)
        balances = self.balances_map(self.group)
        self.assertEqual(balances[self.dev.email], Decimal("-850.00"))

    def test_history_and_detail_endpoints(self):
        self.act_as(self.dev)
        completed = self.client.post(
            RECORD_URL,
            {"group": self.group.id, "paid_to": self.asha.id, "amount": "500.00"},
            format="json",
        ).data
        self.act_as(self.asha)
        pending = self.client.post(
            RECORD_URL,
            {
                "group": self.group.id,
                "paid_by": self.cara.id,
                "paid_to": self.asha.id,
                "amount": "50.00",
            },
            format="json",
        ).data
        cancelled = self.client.post(
            RECORD_URL,
            {
                "group": self.group.id,
                "paid_by": self.cara.id,
                "paid_to": self.ben.id,
                "amount": "10.00",
            },
            format="json",
        ).data
        self.client.post(cancel_url(cancelled["id"]), {}, format="json")

        history = self.client.get(HISTORY_URL)
        self.assertEqual(history.status_code, status.HTTP_200_OK)
        self.assertEqual(len(history.data), 3)
        self.assertEqual(
            {row["status"] for row in history.data},
            {"completed", "pending", "cancelled"},
        )
        # Newest first: cancelled (created last), then pending, then completed.
        self.assertEqual(
            [row["id"] for row in history.data],
            [cancelled["id"], pending["id"], completed["id"]],
        )
        self.assertIn("from", history.data[0])
        self.assertIn("to", history.data[0])

        only_completed = self.client.get(HISTORY_URL, {"status": "completed"})
        self.assertEqual(only_completed.status_code, status.HTTP_200_OK)
        self.assertEqual([row["id"] for row in only_completed.data], [completed["id"]])

        only_pending = self.client.get(HISTORY_URL, {"status": "PENDING"})
        self.assertEqual([row["id"] for row in only_pending.data], [pending["id"]])

        bad_status = self.client.get(HISTORY_URL, {"status": "bogus"})
        self.assertEqual(bad_status.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("status", bad_status.data)

        filtered_group = self.client.get(
            HISTORY_URL, {"groupId": self.group.id}
        )
        self.assertEqual(filtered_group.status_code, status.HTTP_200_OK)
        self.assertEqual(len(filtered_group.data), 3)

        detail = self.client.get(detail_url(completed["id"]))
        self.assertEqual(detail.status_code, status.HTTP_200_OK, detail.data)
        self.assertEqual(detail.data["id"], completed["id"])
        self.assertEqual(detail.data["group"], self.group.id)
        self.assertEqual(detail.data["groupId"], self.group.id)
        self.assertEqual(detail.data["groupName"], "Goa Trip")
        self.assertEqual(detail.data["paid_by"], self.dev.id)
        self.assertEqual(detail.data["paid_to"], self.asha.id)
        self.assertEqual(detail.data["from"]["id"], self.dev.id)
        self.assertEqual(detail.data["to"]["id"], self.asha.id)
        self.assertEqual(detail.data["amount"], "500.00")
        self.assertEqual(detail.data["currency"], "INR")
        self.assertEqual(detail.data["status"], "completed")
        self.assertEqual(str(detail.data["paid_at"]).replace("Z", "+00:00")[:10], str(timezone.now().date()))

        self.assertEqual(
            self.client.get(detail_url(999999)).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # Unmapped methods are rejected with 405.
        self.assertEqual(
            self.client.put(detail_url(completed["id"]), {}, format="json").status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        self.assertEqual(
            self.client.delete(detail_url(completed["id"])).status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        self.assertEqual(
            self.client.post(SUMMARY_URL, {}, format="json").status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        self.assertEqual(
            self.client.get(RECORD_URL).status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )


# ---------------------------------------------------------------------------
# Expense edit/delete interaction with completed settlements
# ---------------------------------------------------------------------------


class ExpenseSettlementConsistencyTests(SettlementTestBase):
    def setUp(self):
        super().setUp()
        self.group = self.make_group(
            creator=self.asha, members=[self.ben], name="Flatmates", currency="INR"
        )
        # Asha pays 100.00 split equally (50/50): raw Asha +50, Ben -50.
        self.expense = self.add_expense(
            self.group,
            self.asha,
            "100.00",
            self.equal_splits([self.asha, self.ben]),
            title="Groceries",
        )
        # Ben pays Asha 50.00 -> fully settled (final balances 0/0).
        self.act_as(self.ben)
        response = self.client.post(
            RECORD_URL,
            {"group": self.group.id, "paid_to": self.asha.id, "amount": "50.00"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)

    def test_balances_recompute_live_after_allowed_expense_edit(self):
        self.act_as(self.asha)
        # Doubling the expense keeps the same signs: raw A +100, B -100 and
        # final (after Ben's 50 payment) A +50, B -50.
        response = self.client.patch(
            f"/api/expenses/{self.expense.id}/",
            {"amount": "200.00"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        balances = self.balances_map(self.group)
        self.assertEqual(balances[self.asha.email], Decimal("50.00"))
        self.assertEqual(balances[self.ben.email], Decimal("-50.00"))
        self.assertEqual(
            self.suggestion_tuples(self.group),
            [(self.ben.id, self.asha.id, Decimal("50.00"))],
        )
        # Settlement history is preserved untouched.
        settlement = Settlement.objects.get()
        self.assertEqual(settlement.status, Settlement.Status.COMPLETED)
        self.assertEqual(settlement.amount, Decimal("50.00"))

    def test_edit_that_would_over_settle_is_rejected_atomically(self):
        self.act_as(self.asha)
        response = self.client.patch(
            f"/api/expenses/{self.expense.id}/",
            {"amount": "50.00"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertIn("detail", response.data)
        self.expense.refresh_from_db()
        self.assertEqual(self.expense.amount, Decimal("100.00"))
        # Splits untouched as well.
        self.assertEqual(
            sorted(self.expense.splits.values_list("share_amount", flat=True)),
            [Decimal("50.00"), Decimal("50.00")],
        )
        # Balances remain fully settled.
        balances = self.balances_map(self.group)
        self.assertEqual(balances[self.asha.email], Decimal("0.00"))
        self.assertEqual(balances[self.ben.email], Decimal("0.00"))

    def test_delete_that_would_contradict_completed_settlement_is_rejected(self):
        self.act_as(self.asha)
        response = self.client.delete(f"/api/expenses/{self.expense.id}/")
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertTrue(Expense.objects.filter(pk=self.expense.id).exists())
        balances = self.balances_map(self.group)
        self.assertEqual(balances[self.asha.email], Decimal("0.00"))
        self.assertEqual(balances[self.ben.email], Decimal("0.00"))

    def test_create_expense_that_would_contradict_completed_settlement_is_rejected(self):
        # Ben paying 30.00 for Asha's share would make raw Asha +20 while Asha
        # already received 50 -> Asha would be overpaid (final -30).
        self.act_as(self.asha)
        response = self.client.post(
            "/api/expenses/",
            {
                "group": self.group.id,
                "title": "Refund mistake",
                "amount": "30.00",
                "paid_by": self.ben.id,
                "split_type": "exact",
                "splits": [
                    {"user_id": self.asha.id, "amount": "30.00"},
                    {"user_id": self.ben.id, "amount": "0.00"},
                ],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT, response.data)
        self.assertEqual(Expense.objects.filter(group=self.group).count(), 1)
        balances = self.balances_map(self.group)
        self.assertEqual(balances[self.asha.email], Decimal("0.00"))

    def test_expenses_without_completed_settlements_are_unrestricted(self):
        # A fresh expense in a group without completed settlements can be edited
        # and deleted freely.
        group = self.make_four_member_group(name="Fresh", currency="INR")
        expense = self.add_expense(
            group,
            self.asha,
            "100.00",
            self.equal_splits(self.users),
            title="Dinner",
        )
        self.act_as(self.asha)
        patched = self.client.patch(
            f"/api/expenses/{expense.id}/",
            {"amount": "200.00"},
            format="json",
        )
        self.assertEqual(patched.status_code, status.HTTP_200_OK, patched.data)
        deleted = self.client.delete(f"/api/expenses/{expense.id}/")
        self.assertEqual(deleted.status_code, status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Service-level safety checks
# ---------------------------------------------------------------------------


class SettlementServiceTests(SettlementTestBase):
    def test_record_settlement_service_rolls_back_on_validation_error(self):
        group = self.make_four_member_group()
        self.add_four_member_example(group)
        with self.assertRaises(ValidationError) as ctx:
            services.record_settlement(
                user=self.dev,
                data={
                    "group": group,
                    "paid_to": self.asha,
                    "amount": Decimal("1100.01"),
                },
            )
        self.assertIn("amount", ctx.exception.detail)
        self.assertEqual(Settlement.objects.count(), 0)

    def test_ensure_settlements_consistent_is_noop_without_completed(self):
        group = self.make_four_member_group()
        self.add_four_member_example(group)
        # Should not raise even though balances have mixed signs.
        services.ensure_settlements_consistent(group)

    def test_group_currency_cannot_change_when_settlements_exist(self):
        group = self.make_four_member_group()
        self.add_four_member_example(group)
        self.act_as(self.dev)
        self.client.post(
            RECORD_URL,
            {"group": group.id, "paid_to": self.asha.id, "amount": "100.00"},
            format="json",
        )
        self.act_as(self.asha)
        response = self.client.patch(
            f"/api/groups/{group.id}/",
            {"currency": "USD"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("currency", response.data)
        group.refresh_from_db()
        self.assertEqual(group.currency, "INR")
