"""
Tests for the dashboard API (Task 4) and profile/settings integration.

Run with:
    python manage.py test apps.dashboard -v 2
"""

from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from apps.expenses import services as expense_services
from apps.groups.models import Group, GroupMember
from apps.settlements import services as settlement_services

User = get_user_model()

PASSWORD = "StrongPass123!"
DASHBOARD_URL = "/api/dashboard/"
SETTLEMENT_RECORD_URL = "/api/settlements/record/"
PROFILE_URL = "/api/auth/profile/"
SETTINGS_URL = "/api/auth/settings/"


class DashboardAPITestBase(APITestCase):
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

    def make_group(self, creator, members=(), name="Goa Trip", currency="INR"):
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

    def add_expense(
        self,
        group,
        payer,
        amount,
        users,
        *,
        title="Expense",
        expense_date=None,
    ):
        data = {
            "group": group,
            "title": title,
            "amount": Decimal(str(amount)),
            "paid_by": payer,
            "split_type": "equal",
            "splits": [{"user_id": user.id} for user in users],
        }
        if expense_date is not None:
            data["expense_date"] = expense_date
        return expense_services.create_expense(user=payer, data=data)

    def add_four_member_example(self, group):
        self.add_expense(group, self.asha, "2400.00", self.users, title="Hotel")
        self.add_expense(group, self.ben, "1200.00", self.users, title="Food")
        self.add_expense(group, self.cara, "800.00", self.users, title="Cab")

    def set_currency(self, user, currency):
        user.settings.currency = currency
        user.settings.save(update_fields=["currency"])

    def act_as(self, user):
        self.client.force_authenticate(user=user)


class DashboardAPITests(DashboardAPITestBase):
    def test_dashboard_requires_authentication(self):
        self.client.force_authenticate(user=None)
        self.assertEqual(
            self.client.get(DASHBOARD_URL).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        bad_token = self.client.get(
            DASHBOARD_URL, HTTP_AUTHORIZATION="Bearer not.a.valid.token"
        )
        self.assertEqual(bad_token.status_code, status.HTTP_401_UNAUTHORIZED)

        token = str(RefreshToken.for_user(self.asha).access_token)
        response = APIClient().get(
            DASHBOARD_URL, HTTP_AUTHORIZATION=f"Bearer {token}"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)

    def test_empty_dashboard_for_new_user(self):
        self.set_currency(self.asha, "INR")
        self.act_as(self.asha)
        response = self.client.get(DASHBOARD_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        data = response.data

        self.assertEqual(data["user"]["id"], self.asha.id)
        self.assertEqual(data["user"]["email"], "asha@example.com")
        self.assertEqual(data["user"]["name"], "Asha Rao")
        self.assertEqual(data["totalGroups"], 0)
        self.assertEqual(data["recentGroups"], [])
        self.assertEqual(data["totalExpenses"], "0.00")
        self.assertEqual(data["totalOwed"], "0.00")
        self.assertEqual(data["totalOwes"], "0.00")
        self.assertEqual(data["netBalance"], "0.00")
        self.assertEqual(data["currency"], "INR")
        self.assertEqual(data["byCurrency"], {})
        self.assertEqual(data["recentExpenses"], [])
        self.assertEqual(data["recentSettlements"], [])
        self.assertEqual(data["groups"], [])
        self.assertEqual(data["transactions"], [])
        self.assertEqual(data["friends"], [])
        self.assertEqual(data["summary"]["totalExpenses"], "0.00")
        self.assertEqual(data["summary"]["groupCount"], 0)
        self.assertEqual(data["summary"]["currency"], "INR")

    def test_dashboard_payload_for_four_member_example(self):
        group = self.make_group(self.asha, [self.ben, self.cara, self.dev])
        self.add_four_member_example(group)
        self.set_currency(self.asha, "INR")

        # Dev pays Asha 500.00: balances Asha +800, Ben +100, Cara -300, Dev -600.
        self.act_as(self.dev)
        recorded = self.client.post(
            SETTLEMENT_RECORD_URL,
            {"group": group.id, "paid_to": self.asha.id, "amount": "500.00"},
            format="json",
        )
        self.assertEqual(recorded.status_code, status.HTTP_201_CREATED, recorded.data)

        self.act_as(self.asha)
        response = self.client.get(DASHBOARD_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        data = response.data

        # Summary (preferred currency INR).
        self.assertEqual(data["currency"], "INR")
        self.assertEqual(data["totalGroups"], 1)
        self.assertEqual(data["totalExpenses"], "4400.00")
        self.assertEqual(data["totalOwed"], "800.00")
        self.assertEqual(data["totalOwes"], "0.00")
        self.assertEqual(data["netBalance"], "800.00")

        summary = data["summary"]
        self.assertEqual(summary["totalExpenses"], "4400.00")
        self.assertEqual(summary["totalOwed"], "800.00")
        self.assertEqual(summary["totalOwes"], "0.00")
        self.assertEqual(summary["netBalance"], "800.00")
        self.assertEqual(summary["currency"], "INR")
        self.assertEqual(summary["groupCount"], 1)
        self.assertEqual(summary["owedByCount"], 2)  # Dev (600) and Cara (200)
        self.assertEqual(summary["owesToCount"], 0)

        # Groups block.
        self.assertEqual(len(data["groups"]), 1)
        item = data["groups"][0]
        self.assertEqual(item["group"]["id"], group.id)
        self.assertEqual(item["group"]["name"], "Goa Trip")
        self.assertEqual(item["group"]["currency"], "INR")
        self.assertEqual(len(item["group"]["members"]), 4)
        self.assertEqual(item["type"], "trip")
        self.assertEqual(item["expenseCount"], 3)
        self.assertEqual(item["balance"], "800.00")
        self.assertFalse(item["is_settled"])
        self.assertEqual(len(data["recentGroups"]), 1)
        self.assertEqual(data["recentGroups"][0]["group"]["id"], group.id)

        # Recent expenses / transactions (newest first by date, then creation).
        self.assertEqual(len(data["recentExpenses"]), 3)
        self.assertEqual(
            {row["title"] for row in data["recentExpenses"]},
            {"Hotel", "Food", "Cab"},
        )
        self.assertEqual(len(data["transactions"]), 3)
        stylist = {
            row["expense"]["title"]: (row["paidByName"], row["groupName"])
            for row in data["transactions"]
        }
        self.assertEqual(stylist["Hotel"], ("Asha", "Goa Trip"))
        self.assertEqual(stylist["Food"], ("Ben", "Goa Trip"))
        self.assertEqual(stylist["Cab"], ("Cara", "Goa Trip"))

        # Recent settlement activity includes pending/completed/cancelled records.
        self.assertEqual(len(data["recentSettlements"]), 1)
        settlement = data["recentSettlements"][0]
        self.assertEqual(settlement["status"], "completed")
        self.assertEqual(settlement["amount"], "500.00")
        self.assertEqual(settlement["from"]["id"], self.dev.id)
        self.assertEqual(settlement["to"]["id"], self.asha.id)
        self.assertEqual(settlement["group"], group.id)

        # Friends: other active members across the user's groups, no duplicates.
        friend_ids = {friend["id"] for friend in data["friends"]}
        self.assertEqual(friend_ids, {self.ben.id, self.cara.id, self.dev.id})
        friend_emails = {friend["email"] for friend in data["friends"]}
        self.assertIn("ben@example.com", friend_emails)
        self.assertNotIn("asha@example.com", friend_emails)
        for friend in data["friends"]:
            self.assertIn("avatarUrl", friend)
            self.assertIn("name", friend)

        # Per-currency breakdown mirrors the summary.
        self.assertEqual(set(data["byCurrency"].keys()), {"INR"})
        self.assertEqual(data["byCurrency"]["INR"]["totalExpenses"], "4400.00")
        self.assertEqual(data["byCurrency"]["INR"]["totalOwed"], "800.00")

    def test_dashboard_for_debtor(self):
        group = self.make_group(self.asha, [self.ben, self.cara, self.dev])
        self.add_four_member_example(group)
        self.set_currency(self.dev, "INR")

        self.act_as(self.dev)
        response = self.client.get(DASHBOARD_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        data = response.data
        self.assertEqual(data["totalOwed"], "0.00")
        self.assertEqual(data["totalOwes"], "1100.00")
        self.assertEqual(data["netBalance"], "-1100.00")
        self.assertEqual(data["summary"]["owesToCount"], 1)  # Asha
        self.assertEqual(data["summary"]["owedByCount"], 0)
        self.assertEqual(data["groups"][0]["balance"], "-1100.00")
        self.assertEqual(data["groups"][0]["is_settled"], False)
        # No settlements yet for this user.
        self.assertEqual(data["recentSettlements"], [])

        recorded = self.client.post(
            SETTLEMENT_RECORD_URL,
            {"group": group.id, "paid_to": self.asha.id, "amount": "500.00"},
            format="json",
        )
        self.assertEqual(recorded.status_code, status.HTTP_201_CREATED)
        after = self.client.get(DASHBOARD_URL).data
        self.assertEqual(after["totalOwes"], "600.00")
        self.assertEqual(after["netBalance"], "-600.00")
        self.assertEqual(len(after["recentSettlements"]), 1)

    def test_dashboard_separates_currencies_and_only_includes_active_groups(self):
        # INR group: Asha paid 100 split with Ben -> Asha +50.
        inr_group = self.make_group(
            self.asha, [self.ben], name="Goa Trip", currency="INR"
        )
        self.add_expense(inr_group, self.asha, "100.00", [self.asha, self.ben], title="INR expense")

        # USD group: Asha paid 200 split with Cara -> Asha +100.
        usd_group = self.make_group(
            self.asha, [self.cara], name="Office Team", currency="USD"
        )
        self.add_expense(usd_group, self.asha, "200.00", [self.asha, self.cara], title="USD expense")

        # Group where Asha was removed: must not appear anywhere.
        former_group = self.make_group(
            self.asha, [self.dev], name="Old Trip", currency="INR"
        )
        self.add_expense(former_group, self.dev, "90.00", [self.dev, self.asha], title="Former expense")
        membership = GroupMember.objects.get(group=former_group, user=self.asha)
        membership.is_active = False
        membership.save(update_fields=["is_active"])

        # Another user's group Asha is not part of.
        outsider_group = self.make_group(
            self.outsider, [self.dev], name="Private", currency="INR"
        )
        self.add_expense(outsider_group, self.outsider, "500.00", [self.outsider, self.dev], title="Private expense")

        self.set_currency(self.asha, "INR")
        self.act_as(self.asha)
        response = self.client.get(DASHBOARD_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        data = response.data

        self.assertEqual(data["totalGroups"], 2)
        self.assertEqual(len(data["groups"]), 2)
        self.assertEqual(
            {item["group"]["id"] for item in data["groups"]},
            {inr_group.id, usd_group.id},
        )
        self.assertEqual(len(data["friends"]), 2)
        self.assertEqual({f["id"] for f in data["friends"]}, {self.ben.id, self.cara.id})

        # Summary is in preferred currency INR and does not add USD amounts.
        self.assertEqual(data["currency"], "INR")
        self.assertEqual(data["totalExpenses"], "100.00")
        self.assertEqual(data["totalOwed"], "50.00")
        self.assertEqual(data["netBalance"], "50.00")
        self.assertEqual(data["summary"]["groupCount"], 2)  # across all active groups
        self.assertEqual(set(data["byCurrency"].keys()), {"INR", "USD"})
        self.assertEqual(data["byCurrency"]["INR"]["totalExpenses"], "100.00")
        self.assertEqual(data["byCurrency"]["INR"]["totalOwed"], "50.00")
        self.assertEqual(data["byCurrency"]["USD"]["totalExpenses"], "200.00")
        self.assertEqual(data["byCurrency"]["USD"]["totalOwed"], "100.00")

        # Each group balance is expressed in its own currency.
        by_group = {item["group"]["id"]: item for item in data["groups"]}
        self.assertEqual(by_group[inr_group.id]["balance"], "50.00")
        self.assertEqual(by_group[inr_group.id]["currency"], "INR")
        self.assertEqual(by_group[usd_group.id]["balance"], "100.00")
        self.assertEqual(by_group[usd_group.id]["currency"], "USD")

        # Recent expenses only from active groups.
        titles = {row["title"] for row in data["recentExpenses"]}
        self.assertEqual(titles, {"INR expense", "USD expense"})

        # Group type inference.
        self.assertEqual(by_group[usd_group.id]["type"], "work")

        # Switching preferred currency changes the top-level summary.
        self.set_currency(self.asha, "USD")
        usd_data = self.client.get(DASHBOARD_URL).data
        self.assertEqual(usd_data["currency"], "USD")
        self.assertEqual(usd_data["totalExpenses"], "200.00")
        self.assertEqual(usd_data["totalOwed"], "100.00")
        self.assertEqual(usd_data["netBalance"], "100.00")
        self.assertEqual(usd_data["summary"]["groupCount"], 2)

    def test_dashboard_settled_group_and_recent_limits(self):
        group = self.make_group(self.asha, [self.ben], name="Flatmates", currency="INR")
        self.add_expense(group, self.asha, "100.00", [self.asha, self.ben], title="Rent")
        self.set_currency(self.asha, "INR")
        self.act_as(self.ben)
        # Ben settles the full 50 he owes.
        self.client.post(
            SETTLEMENT_RECORD_URL,
            {"group": group.id, "paid_to": self.asha.id, "amount": "50.00"},
            format="json",
        )

        self.act_as(self.asha)
        data = self.client.get(DASHBOARD_URL).data
        self.assertEqual(data["groups"][0]["balance"], "0.00")
        self.assertTrue(data["groups"][0]["is_settled"])
        self.assertEqual(data["totalOwed"], "0.00")
        self.assertEqual(data["totalOwes"], "0.00")
        self.assertEqual(data["netBalance"], "0.00")
        self.assertEqual(data["summary"]["owedByCount"], 0)
        self.assertEqual(data["summary"]["owesToCount"], 0)
        self.assertEqual(len(data["recentSettlements"]), 1)
        self.assertEqual(data["recentSettlements"][0]["status"], "completed")

    def test_recent_lists_are_ordered_and_capped(self):
        group = self.make_group(
            self.asha, [self.ben, self.cara, self.dev], name="Big Trip", currency="INR"
        )
        base_date = timezone.localdate()
        for index in range(12):
            self.add_expense(
                group,
                self.asha,
                "10.00",
                self.users,
                title=f"Expense {index:02d}",
                expense_date=base_date - timedelta(days=20 - index),
            )
        self.set_currency(self.asha, "INR")
        self.act_as(self.asha)
        data = self.client.get(DASHBOARD_URL).data
        self.assertEqual(len(data["recentExpenses"]), 10)
        self.assertEqual(len(data["transactions"]), 10)
        # Newest expense_date first -> index 11.
        self.assertEqual(data["recentExpenses"][0]["title"], "Expense 11")
        self.assertEqual(data["recentExpenses"][-1]["title"], "Expense 02")


# ---------------------------------------------------------------------------
# Profile / settings integration
# ---------------------------------------------------------------------------


class ProfileSettingsIntegrationTests(DashboardAPITestBase):
    def test_profile_includes_account_settings_and_security(self):
        self.set_currency(self.asha, "INR")
        self.act_as(self.asha)
        response = self.client.get(PROFILE_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        data = response.data

        # Account details (existing fields preserved).
        self.assertEqual(data["id"], self.asha.id)
        self.assertEqual(data["name"], "Asha Rao")
        self.assertEqual(data["email"], "asha@example.com")

        # Currency + notification preferences.
        self.assertEqual(data["settings"]["currency"], "INR")
        self.assertTrue(data["settings"]["email_notifications"])
        self.assertTrue(data["settings"]["push_notifications"])
        self.assertTrue(data["settings"]["settlement_reminders"])
        self.assertTrue(data["settings"]["emailNotifications"])
        self.assertTrue(data["settings"]["pushNotifications"])

        # Security / privacy settings.
        security = data["security"]
        self.assertIn("two_factor_enabled", security)
        self.assertIn("twoFactorEnabled", security)
        self.assertFalse(security["two_factor_enabled"])
        self.assertTrue(security["profile_visible_to_group_members"])
        self.assertTrue(security["has_usable_password"])
        self.assertIn("/api/auth/change-password/", security["password_change_endpoint"])
        self.assertIn("last_login", security)

        # PATCH profile still updates account details and returns nested blocks.
        patched = self.client.patch(
            PROFILE_URL, {"name": "Asha R."}, format="json"
        )
        self.assertEqual(patched.status_code, status.HTTP_200_OK, patched.data)
        self.assertEqual(patched.data["name"], "Asha R.")
        self.assertEqual(patched.data["settings"]["currency"], "INR")

    def test_settings_endpoint_updates_currency_notifications_and_security_preferences(self):
        self.act_as(self.asha)
        response = self.client.patch(
            SETTINGS_URL,
            {
                "currency": "EUR",
                "emailNotifications": False,
                "pushNotifications": False,
                "settlementReminders": False,
                "two_factor_enabled": True,
                "profileVisibleToGroupMembers": False,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        data = response.data
        self.assertEqual(data["currency"], "EUR")
        self.assertFalse(data["email_notifications"])
        self.assertFalse(data["emailNotifications"])
        self.assertFalse(data["push_notifications"])
        self.assertFalse(data["settlement_reminders"])
        self.assertFalse(data["settlementReminders"])
        self.assertTrue(data["two_factor_enabled"])
        self.assertTrue(data["twoFactorEnabled"])
        self.assertFalse(data["profile_visible_to_group_members"])
        self.assertFalse(data["profileVisibleToGroupMembers"])

        self.asha.settings.refresh_from_db()
        self.assertEqual(self.asha.settings.currency, "EUR")
        self.assertTrue(self.asha.settings.two_factor_enabled)
        self.assertFalse(self.asha.settings.profile_visible_to_group_members)

        # Reflected on the profile security block too.
        profile = self.client.get(PROFILE_URL).data
        self.assertEqual(profile["settings"]["currency"], "EUR")
        self.assertTrue(profile["security"]["two_factor_enabled"])
        self.assertFalse(profile["security"]["profile_visible_to_group_members"])

    def test_settlement_summary_uses_updated_currency_preference(self):
        group = self.make_group(self.asha, [self.ben], name="Trip", currency="EUR")
        self.add_expense(group, self.asha, "100.00", [self.asha, self.ben], title="Train")
        self.act_as(self.asha)
        # Default preference USD: summary top-level is 0 in USD, EUR kept separate.
        before = self.client.get("/api/settlements/summary/").data
        self.assertEqual(before["currency"], "USD")
        self.assertEqual(before["totalOwed"], "0.00")
        self.assertEqual(before["by_currency"]["EUR"]["totalOwed"], "50.00")

        self.client.patch(SETTINGS_URL, {"currency": "EUR"}, format="json")
        after = self.client.get("/api/settlements/summary/").data
        self.assertEqual(after["currency"], "EUR")
        self.assertEqual(after["totalOwed"], "50.00")
        self.assertEqual(after["netBalance"], "50.00")
