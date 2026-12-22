"""
API, permission and model tests for the groups app (Task 2).

Run with:
    python manage.py test apps.groups apps.invitations -v 2

Tests authenticate with ``force_authenticate`` for speed (except one JWT
integration test) and never touch the configured PostgreSQL database: the
Django test runner creates its own isolated test database.
"""

import tempfile
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from PIL import Image
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from . import services
from .models import Group, GroupMember

User = get_user_model()

GROUPS_URL = "/api/groups/"


def detail_url(pk):
    return f"/api/groups/{pk}/"


def members_url(pk):
    return f"/api/groups/{pk}/members/"


def member_detail_url(pk, user_id):
    return f"/api/groups/{pk}/members/{user_id}/"


def make_image_file(
    name="group.png",
    content_type="image/png",
    image_format="PNG",
    padding_bytes=0,
):
    buffer = BytesIO()
    Image.new("RGB", (32, 32), (16, 185, 129)).save(buffer, format=image_format)
    data = buffer.getvalue() + (b"\x00" * padding_bytes)
    return SimpleUploadedFile(name, data, content_type=content_type)


class GroupAPITestBase(APITestCase):
    """Shared users and helpers for the group API tests."""

    @classmethod
    def setUpTestData(cls):
        # No password is needed: tests use force_authenticate / JWTs directly.
        cls.admin = User.objects.create_user(
            email="admin@example.com", full_name="Ada Admin", password=None
        )
        cls.member = User.objects.create_user(
            email="member@example.com", full_name="Mia Member", password=None
        )
        cls.other = User.objects.create_user(
            email="other@example.com", full_name="Owen Other", password=None
        )
        cls.outsider = User.objects.create_user(
            email="outsider@example.com", full_name="Oscar Outsider", password=None
        )

    def auth(self, user):
        self.client.force_authenticate(user=user)

    def make_group(self, *, creator=None, name="Trip", description="", currency="USD", **kwargs):
        creator = creator or self.admin
        group = Group.objects.create(
            name=name,
            description=description,
            currency=currency,
            created_by=creator,
            **kwargs,
        )
        GroupMember.objects.create(
            group=group, user=creator, role=GroupMember.Role.ADMIN, is_active=True
        )
        return group

    def add_member(self, group, user, role=GroupMember.Role.MEMBER, is_active=True):
        return GroupMember.objects.create(
            group=group, user=user, role=role, is_active=is_active
        )


# ---------------------------------------------------------------------------
# Creation
# ---------------------------------------------------------------------------


class GroupCreationTests(GroupAPITestBase):
    def test_create_group_requires_authentication(self):
        response = self.client.post(GROUPS_URL, {"name": "No Auth"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(Group.objects.count(), 0)

    def test_create_group_makes_creator_admin_member(self):
        self.auth(self.admin)
        response = self.client.post(
            GROUPS_URL,
            {"name": "Bali Trip", "description": "Summer holiday", "currency": "EUR"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        group = Group.objects.get()
        self.assertEqual(group.name, "Bali Trip")
        self.assertEqual(group.description, "Summer holiday")
        self.assertEqual(group.currency, "EUR")
        self.assertEqual(group.created_by, self.admin)

        membership = GroupMember.objects.get(group=group, user=self.admin)
        self.assertEqual(membership.role, GroupMember.Role.ADMIN)
        self.assertTrue(membership.is_active)

        data = response.data
        self.assertEqual(data["role"], "admin")
        self.assertTrue(data["is_admin"])
        self.assertEqual(data["member_count"], 1)
        self.assertEqual(len(data["members"]), 1)
        self.assertEqual(data["members"][0]["user_id"], self.admin.id)
        self.assertEqual(data["members"][0]["role"], "admin")
        self.assertEqual(data["members"][0]["name"], "Ada Admin")
        self.assertTrue(data["members"][0]["is_active"])
        self.assertEqual(data["created_by"], self.admin.id)
        self.assertEqual(data["createdBy"], self.admin.id)
        self.assertEqual(data["creator"]["email"], "admin@example.com")
        self.assertIn("createdAt", data)
        self.assertIn("updatedAt", data)
        self.assertIn("joinedAt", data["members"][0])
        self.assertIsNone(data["imageUrl"])
        self.assertIsNone(data["group_image"])

    def test_create_group_defaults_currency_and_description(self):
        self.auth(self.admin)
        response = self.client.post(GROUPS_URL, {"name": "Default Group"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        group = Group.objects.get()
        self.assertEqual(group.currency, "USD")
        self.assertEqual(group.description, "")
        self.assertFalse(group.group_image)
        self.assertEqual(response.data["currency"], "USD")

    def test_create_group_validates_name(self):
        self.auth(self.admin)
        invalid_payloads = [
            {},
            {"name": ""},
            {"name": "   "},
            {"name": "A"},
            {"name": "  B  "},
            {"name": "x" * 121},
        ]
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                response = self.client.post(GROUPS_URL, payload, format="json")
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("name", response.data)
        self.assertEqual(Group.objects.count(), 0)

    def test_create_group_validates_currency_and_description(self):
        self.auth(self.admin)
        bad_currency = self.client.post(
            GROUPS_URL, {"name": "Bad Currency", "currency": "ZZZ"}, format="json"
        )
        self.assertEqual(bad_currency.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("currency", bad_currency.data)

        too_long = self.client.post(
            GROUPS_URL, {"name": "Long Desc", "description": "x" * 2001}, format="json"
        )
        self.assertEqual(too_long.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("description", too_long.data)
        self.assertEqual(Group.objects.count(), 0)

    def test_create_group_accepts_lowercase_currency_and_trims_fields(self):
        self.auth(self.admin)
        response = self.client.post(
            GROUPS_URL,
            {"name": "  Goa Trip  ", "description": "  Beaches  ", "currency": "inr"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        group = Group.objects.get()
        self.assertEqual(group.name, "Goa Trip")
        self.assertEqual(group.currency, "INR")
        self.assertEqual(response.data["currency"], "INR")

    def test_create_group_ignores_client_supplied_ownership_fields(self):
        self.auth(self.admin)
        response = self.client.post(
            GROUPS_URL,
            {
                "name": "Safe Group",
                "created_by": self.outsider.id,
                "createdBy": self.outsider.id,
                "role": "member",
                "id": 999,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        group = Group.objects.get()
        self.assertEqual(group.created_by, self.admin)
        self.assertEqual(response.data["role"], "admin")
        self.assertEqual(
            GroupMember.objects.get(group=group, user=self.admin).role, "admin"
        )
        self.assertFalse(GroupMember.objects.filter(group=group, user=self.outsider).exists())

    def test_create_group_with_image_upload(self):
        self.auth(self.admin)
        with tempfile.TemporaryDirectory() as media_root:
            with self.settings(MEDIA_ROOT=media_root):
                response = self.client.post(
                    GROUPS_URL,
                    {
                        "name": "Photo Group",
                        "group_image": make_image_file("cover.png"),
                    },
                    format="multipart",
                )
                self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
                data = response.data
                self.assertTrue(
                    data["imageUrl"].startswith("http://testserver/media/group_images/")
                )
                self.assertEqual(data["image_url"], data["imageUrl"])
                self.assertEqual(data["groupImage"], data["imageUrl"])

                group = Group.objects.get()
                self.assertTrue(group.group_image.name.startswith("group_images/"))
                storage = group.group_image.storage
                self.assertTrue(storage.exists(group.group_image.name))

    def test_create_group_accepts_camel_case_image_alias(self):
        self.auth(self.admin)
        with tempfile.TemporaryDirectory() as media_root:
            with self.settings(MEDIA_ROOT=media_root):
                response = self.client.post(
                    GROUPS_URL,
                    {"name": "Alias Image", "groupImage": make_image_file("cover.jpg", "image/jpeg", "JPEG")},
                    format="multipart",
                )
                self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
                self.assertTrue(Group.objects.get().group_image.name.startswith("group_images/"))

    def test_create_group_rejects_invalid_image_type_oversize_and_conflict(self):
        self.auth(self.admin)
        with tempfile.TemporaryDirectory() as media_root:
            with self.settings(MEDIA_ROOT=media_root):
                bad_type = self.client.post(
                    GROUPS_URL,
                    {"name": "BMP Group", "group_image": make_image_file("cover.bmp", "image/bmp", "BMP")},
                    format="multipart",
                )
                self.assertEqual(bad_type.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("group_image", bad_type.data)

                fake = self.client.post(
                    GROUPS_URL,
                    {
                        "name": "Fake Image",
                        "group_image": SimpleUploadedFile("notes.txt", b"not an image", content_type="text/plain"),
                    },
                    format="multipart",
                )
                self.assertEqual(fake.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("group_image", fake.data)

                oversized = self.client.post(
                    GROUPS_URL,
                    {
                        "name": "Huge Group",
                        "group_image": make_image_file(
                            "huge.png", padding_bytes=5 * 1024 * 1024
                        ),
                    },
                    format="multipart",
                )
                self.assertEqual(oversized.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("group_image", oversized.data)
                self.assertEqual(Group.objects.count(), 0)

    def test_create_group_works_with_jwt_bearer_token(self):
        access = str(RefreshToken.for_user(self.admin).access_token)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        response = self.client.post(GROUPS_URL, {"name": "JWT Group"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(Group.objects.get().created_by, self.admin)


# ---------------------------------------------------------------------------
# Listing and detail
# ---------------------------------------------------------------------------


class GroupTypeTests(GroupAPITestBase):
    def test_group_type_is_saved_returned_and_updatable(self):
        self.auth(self.admin)
        created = self.client.post(
            "/api/groups/", {"name": "Goa", "type": "trip", "currency": "INR"}, format="json"
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        self.assertEqual(created.data["group_type"], "trip")
        self.assertEqual(created.data["type"], "trip")

        default = self.client.post("/api/groups/", {"name": "Misc"}, format="json")
        self.assertEqual(default.data["group_type"], "other")

        updated = self.client.patch(
            f"/api/groups/{created.data['id']}/", {"groupType": "home"}, format="json"
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK, updated.data)
        self.assertEqual(updated.data["type"], "home")

        invalid = self.client.post(
            "/api/groups/", {"name": "Bad", "type": "spaceship"}, format="json"
        )
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)

    def test_dashboard_uses_stored_type(self):
        self.auth(self.admin)
        self.client.post("/api/groups/", {"name": "Plain name", "type": "work"}, format="json")
        data = self.client.get("/api/dashboard/").data
        self.assertEqual(data["groups"][0]["type"], "work")


class GroupListingAndDetailTests(GroupAPITestBase):
    def setUp(self):
        self.group = self.make_group(name="Shared Trip", description="With friends")
        self.add_member(self.group, self.member)
        self.other_group = self.make_group(
            creator=self.other, name="Other Group", description="Not yours"
        )

    def test_list_requires_authentication(self):
        self.assertEqual(self.client.get(GROUPS_URL).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_list_returns_only_groups_with_my_active_membership(self):
        self.auth(self.admin)
        response = self.client.get(GROUPS_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [item["id"] for item in response.data]
        self.assertEqual(ids, [self.group.id])

        self.auth(self.member)
        member_response = self.client.get(GROUPS_URL)
        self.assertEqual([item["id"] for item in member_response.data], [self.group.id])
        self.assertEqual(member_response.data[0]["role"], "member")
        self.assertFalse(member_response.data[0]["is_admin"])

        self.auth(self.outsider)
        outsider_response = self.client.get(GROUPS_URL)
        self.assertEqual(outsider_response.status_code, status.HTTP_200_OK)
        self.assertEqual(outsider_response.data, [])

    def test_list_excludes_groups_with_inactive_membership(self):
        inactive_group = self.make_group(creator=self.other, name="Left Group")
        self.add_member(inactive_group, self.member, is_active=False)

        self.auth(self.member)
        response = self.client.get(GROUPS_URL)
        ids = [item["id"] for item in response.data]
        self.assertIn(self.group.id, ids)
        self.assertNotIn(inactive_group.id, ids)

    def test_detail_visible_to_active_members_only(self):
        self.auth(self.member)
        response = self.client.get(detail_url(self.group.id))
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["id"], self.group.id)
        self.assertEqual(response.data["role"], "member")
        self.assertEqual(response.data["member_count"], 2)

        self.auth(self.outsider)
        self.assertEqual(
            self.client.get(detail_url(self.group.id)).status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_detail_unknown_group_and_unauthenticated(self):
        self.assertEqual(
            self.client.get(detail_url(999999)).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.auth(self.admin)
        self.assertEqual(
            self.client.get(detail_url(999999)).status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_detail_lists_only_active_members(self):
        removed = GroupMember.objects.get(group=self.group, user=self.member)
        removed.is_active = False
        removed.save(update_fields=["is_active"])

        self.auth(self.admin)
        response = self.client.get(detail_url(self.group.id))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["member_count"], 1)
        self.assertEqual([m["user_id"] for m in response.data["members"]], [self.admin.id])

    def test_unsupported_methods_return_405(self):
        self.auth(self.admin)
        self.assertEqual(
            self.client.put(detail_url(self.group.id), {"name": "Nope"}, format="json").status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        self.assertEqual(
            self.client.post(detail_url(self.group.id), {}, format="json").status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        self.assertEqual(
            self.client.delete(GROUPS_URL).status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        self.assertEqual(
            self.client.put(GROUPS_URL, {"name": "Nope"}, format="json").status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    def test_unauthorized_detail_update_and_delete(self):
        self.auth(self.member)
        self.assertEqual(
            self.client.patch(detail_url(self.group.id), {"name": "Hacked"}, format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.delete(detail_url(self.group.id)).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.auth(self.outsider)
        self.assertEqual(
            self.client.patch(detail_url(self.group.id), {"name": "Hacked"}, format="json").status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.delete(detail_url(self.group.id)).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.group.refresh_from_db()
        self.assertEqual(self.group.name, "Shared Trip")


# ---------------------------------------------------------------------------
# Update / delete
# ---------------------------------------------------------------------------


class GroupUpdateDeleteTests(GroupAPITestBase):
    def setUp(self):
        self.group = self.make_group(name="Original", description="Old", currency="USD")
        self.add_member(self.group, self.member)

    def test_admin_can_update_group_information(self):
        self.auth(self.admin)
        response = self.client.patch(
            detail_url(self.group.id),
            {"name": "Renamed", "description": "New description", "currency": "gbp"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.group.refresh_from_db()
        self.assertEqual(self.group.name, "Renamed")
        self.assertEqual(self.group.description, "New description")
        self.assertEqual(self.group.currency, "GBP")
        self.assertEqual(response.data["name"], "Renamed")
        self.assertEqual(response.data["currency"], "GBP")

    def test_partial_update_does_not_reset_other_fields(self):
        self.auth(self.admin)
        response = self.client.patch(
            detail_url(self.group.id), {"description": "Only description"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.group.refresh_from_db()
        self.assertEqual(self.group.name, "Original")
        self.assertEqual(self.group.currency, "USD")
        self.assertEqual(self.group.description, "Only description")

    def test_update_validates_fields(self):
        self.auth(self.admin)
        cases = [
            ({"name": ""}, "name"),
            ({"name": "A"}, "name"),
            ({"currency": "NOPE"}, "currency"),
        ]
        for payload, field in cases:
            with self.subTest(payload=payload):
                response = self.client.patch(detail_url(self.group.id), payload, format="json")
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn(field, response.data)
        self.group.refresh_from_db()
        self.assertEqual(self.group.name, "Original")

    def test_admin_can_update_replace_and_remove_group_image(self):
        with tempfile.TemporaryDirectory() as media_root:
            with self.settings(MEDIA_ROOT=media_root):
                self.auth(self.admin)
                upload = self.client.patch(
                    detail_url(self.group.id),
                    {"group_image": make_image_file("one.png")},
                    format="multipart",
                )
                self.assertEqual(upload.status_code, status.HTTP_200_OK, upload.data)
                self.group.refresh_from_db()
                first_name = self.group.group_image.name
                storage = self.group.group_image.storage
                self.assertTrue(storage.exists(first_name))
                self.assertTrue(upload.data["imageUrl"].startswith("http://testserver/media/"))

                replace = self.client.patch(
                    detail_url(self.group.id),
                    {"groupImage": make_image_file("two.jpg", "image/jpeg", "JPEG")},
                    format="multipart",
                )
                self.assertEqual(replace.status_code, status.HTTP_200_OK, replace.data)
                self.group.refresh_from_db()
                second_name = self.group.group_image.name
                self.assertNotEqual(first_name, second_name)
                self.assertFalse(storage.exists(first_name))
                self.assertTrue(storage.exists(second_name))

                conflict = self.client.patch(
                    detail_url(self.group.id),
                    {
                        "group_image": make_image_file("three.png"),
                        "remove_group_image": True,
                    },
                    format="multipart",
                )
                self.assertEqual(conflict.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("remove_group_image", conflict.data)

                remove = self.client.patch(
                    detail_url(self.group.id),
                    {"removeGroupImage": True},
                    format="json",
                )
                self.assertEqual(remove.status_code, status.HTTP_200_OK, remove.data)
                self.assertIsNone(remove.data["imageUrl"])
                self.group.refresh_from_db()
                self.assertFalse(self.group.group_image)
                self.assertFalse(storage.exists(second_name))

    def test_admin_can_delete_group_and_memberships_cascade(self):
        self.auth(self.admin)
        response = self.client.delete(detail_url(self.group.id))
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Group.objects.filter(pk=self.group.id).exists())
        self.assertEqual(
            GroupMember.objects.filter(group_id=self.group.id).count(), 0
        )

    def test_delete_group_removes_group_image_file(self):
        with tempfile.TemporaryDirectory() as media_root:
            with self.settings(MEDIA_ROOT=media_root):
                self.auth(self.admin)
                upload = self.client.patch(
                    detail_url(self.group.id),
                    {"group_image": make_image_file("delete-me.png")},
                    format="multipart",
                )
                self.assertEqual(upload.status_code, status.HTTP_200_OK, upload.data)
                self.group.refresh_from_db()
                name = self.group.group_image.name
                storage = self.group.group_image.storage
                self.assertTrue(storage.exists(name))

                deleted = self.client.delete(detail_url(self.group.id))
                self.assertEqual(deleted.status_code, status.HTTP_204_NO_CONTENT)
                self.assertFalse(storage.exists(name))


# ---------------------------------------------------------------------------
# Members
# ---------------------------------------------------------------------------


class GroupMemberManagementTests(GroupAPITestBase):
    def setUp(self):
        self.group = self.make_group(name="Household")
        self.add_member(self.group, self.member)

    def test_members_list_permissions_and_shape(self):
        self.assertEqual(
            self.client.get(members_url(self.group.id)).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        self.auth(self.outsider)
        self.assertEqual(
            self.client.get(members_url(self.group.id)).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        self.auth(self.member)
        response = self.client.get(members_url(self.group.id))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)
        by_user = {row["user_id"]: row for row in response.data}
        self.assertEqual(set(by_user), {self.admin.id, self.member.id})
        row = by_user[self.member.id]
        self.assertEqual(row["group"], self.group.id)
        self.assertEqual(row["role"], "member")
        self.assertEqual(row["name"], "Mia Member")
        self.assertEqual(row["email"], "member@example.com")
        self.assertEqual(row["user"]["email"], "member@example.com")
        self.assertIn("joined_at", row)
        self.assertIn("joinedAt", row)
        self.assertIn("avatarUrl", row)
        self.assertTrue(row["is_active"])

    def test_members_list_excludes_inactive_members(self):
        GroupMember.objects.filter(group=self.group, user=self.member).update(
            is_active=False
        )
        self.auth(self.admin)
        response = self.client.get(members_url(self.group.id))
        self.assertEqual([row["user_id"] for row in response.data], [self.admin.id])

    def test_admin_adds_member_by_email_case_insensitive(self):
        self.auth(self.admin)
        response = self.client.post(
            members_url(self.group.id), {"email": "OTHER@Example.com"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        membership = GroupMember.objects.get(group=self.group, user=self.other)
        self.assertEqual(membership.role, GroupMember.Role.MEMBER)
        self.assertTrue(membership.is_active)
        self.assertEqual(response.data["user_id"], self.other.id)
        self.assertEqual(response.data["role"], "member")
        self.assertEqual(response.data["email"], "other@example.com")

        # The newly added member can now see the group.
        self.auth(self.other)
        self.assertEqual(
            self.client.get(detail_url(self.group.id)).status_code, status.HTTP_200_OK
        )
        self.assertIn(
            self.group.id, [g["id"] for g in self.client.get(GROUPS_URL).data]
        )

    def test_admin_adds_member_by_user_id_as_admin(self):
        self.auth(self.admin)
        response = self.client.post(
            members_url(self.group.id),
            {"user_id": self.other.id, "role": "ADMIN"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["role"], "admin")
        self.assertTrue(response.data["is_active"])

        # New admin can manage the group.
        self.auth(self.other)
        updated = self.client.patch(
            detail_url(self.group.id), {"description": "Managed by new admin"}, format="json"
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK, updated.data)

    def test_admin_adds_member_with_camel_case_alias(self):
        self.auth(self.admin)
        response = self.client.post(
            members_url(self.group.id), {"userId": self.other.id}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["user_id"], self.other.id)

    def test_admin_adds_member_with_user_alias(self):
        self.auth(self.admin)
        response = self.client.post(
            members_url(self.group.id), {"user": self.other.id}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["user_id"], self.other.id)

    def test_add_member_prevents_duplicate_memberships(self):
        self.auth(self.admin)
        first = self.client.post(
            members_url(self.group.id), {"user_id": self.other.id}, format="json"
        )
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)

        duplicate = self.client.post(
            members_url(self.group.id), {"user_id": self.other.id}, format="json"
        )
        self.assertEqual(duplicate.status_code, status.HTTP_409_CONFLICT)
        self.assertIn("already a member", duplicate.data["detail"])

        duplicate_by_email = self.client.post(
            members_url(self.group.id), {"email": "other@example.com"}, format="json"
        )
        self.assertEqual(duplicate_by_email.status_code, status.HTTP_409_CONFLICT)

        creator = self.client.post(
            members_url(self.group.id), {"user_id": self.admin.id}, format="json"
        )
        self.assertEqual(creator.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(
            GroupMember.objects.filter(group=self.group, user=self.other).count(), 1
        )

    def test_readding_removed_member_reactivates_single_row(self):
        self.auth(self.admin)
        removed = self.client.delete(member_detail_url(self.group.id, self.other.id))
        self.assertEqual(removed.status_code, status.HTTP_404_NOT_FOUND)  # never a member yet

        added = self.client.post(
            members_url(self.group.id), {"user_id": self.other.id}, format="json"
        )
        self.assertEqual(added.status_code, status.HTTP_201_CREATED, added.data)
        original = GroupMember.objects.get(group=self.group, user=self.other)
        original_joined_at = original.joined_at
        original_pk = original.pk

        removed = self.client.delete(member_detail_url(self.group.id, self.other.id))
        self.assertEqual(removed.status_code, status.HTTP_204_NO_CONTENT)
        original.refresh_from_db()
        self.assertFalse(original.is_active)
        self.assertTrue(original.joined_at == original_joined_at)

        readded = self.client.post(
            members_url(self.group.id), {"email": "other@example.com"}, format="json"
        )
        self.assertEqual(readded.status_code, status.HTTP_201_CREATED, readded.data)
        self.assertEqual(readded.data["id"], original_pk)
        self.assertTrue(readded.data["is_active"])
        original.refresh_from_db()
        self.assertEqual(original.pk, original_pk)
        self.assertTrue(original.is_active)
        self.assertGreaterEqual(original.joined_at, original_joined_at)
        self.assertEqual(
            GroupMember.objects.filter(group=self.group, user=self.other).count(), 1
        )

    def test_add_member_validation_errors(self):
        self.auth(self.admin)
        cases = [
            ({}, "user_id"),
            ({"user_id": 999999}, "user_id"),
            ({"user_id": 0}, "user_id"),
            ({"user_id": "abc"}, "user_id"),
            ({"email": "nobody@example.com"}, "email"),
            ({"email": "not-an-email"}, "email"),
            ({"user_id": self.other.id, "email": self.member.email}, "email"),
            ({"user_id": self.other.id, "role": "owner"}, "role"),
        ]
        for payload, field in cases:
            with self.subTest(payload=payload):
                response = self.client.post(members_url(self.group.id), payload, format="json")
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn(field, response.data)
        self.assertFalse(
            GroupMember.objects.filter(group=self.group, user=self.other).exists()
        )

    def test_add_member_permissions(self):
        self.auth(self.member)  # non-admin member
        self.assertEqual(
            self.client.post(members_url(self.group.id), {"user_id": self.other.id}, format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.auth(self.outsider)
        self.assertEqual(
            self.client.post(members_url(self.group.id), {"user_id": self.other.id}, format="json").status_code,
            status.HTTP_404_NOT_FOUND,
        )

        self.client.force_authenticate(user=None)
        self.assertEqual(
            self.client.post(members_url(self.group.id), {"user_id": self.other.id}, format="json").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertFalse(
            GroupMember.objects.filter(group=self.group, user=self.other).exists()
        )

    def test_join_via_member_alias_by_outsider_does_not_leak_group(self):
        self.auth(self.outsider)
        response = self.client.post(
            members_url(self.group.id), {"user_id": self.outsider.id}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_admin_removes_member_and_access_is_revoked(self):
        self.auth(self.admin)
        response = self.client.delete(member_detail_url(self.group.id, self.member.id))
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        membership = GroupMember.objects.get(group=self.group, user=self.member)
        self.assertFalse(membership.is_active)

        # Removed from member list and member_count.
        members = self.client.get(members_url(self.group.id))
        self.assertEqual([row["user_id"] for row in members.data], [self.admin.id])
        detail = self.client.get(detail_url(self.group.id))
        self.assertEqual(detail.data["member_count"], 1)

        # The removed member loses access immediately.
        self.auth(self.member)
        self.assertEqual(
            self.client.get(detail_url(self.group.id)).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertNotIn(
            self.group.id, [g["id"] for g in self.client.get(GROUPS_URL).data]
        )

        # Removing again (or a user who was never a member) returns 404.
        self.auth(self.admin)
        self.assertEqual(
            self.client.delete(member_detail_url(self.group.id, self.member.id)).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.delete(member_detail_url(self.group.id, self.outsider.id)).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.delete(member_detail_url(self.group.id, 999999)).status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_member_can_leave_group_but_not_remove_others(self):
        self.auth(self.member)
        other_url = member_detail_url(self.group.id, self.admin.id)
        self.assertEqual(
            self.client.delete(other_url).status_code, status.HTTP_403_FORBIDDEN
        )
        own_url = member_detail_url(self.group.id, self.member.id)
        self.assertEqual(
            self.client.delete(own_url).status_code, status.HTTP_204_NO_CONTENT
        )
        self.assertFalse(
            GroupMember.objects.get(group=self.group, user=self.member).is_active
        )
        # The group is no longer visible to the member who left.
        self.assertEqual(
            self.client.get(f"/api/groups/{self.group.id}/").status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_last_admin_cannot_leave(self):
        self.auth(self.admin)
        response = self.client.delete(member_detail_url(self.group.id, self.admin.id))
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_non_admin_cannot_remove_members(self):
        self.auth(self.member)
        self.assertEqual(
            self.client.delete(member_detail_url(self.group.id, self.admin.id)).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertTrue(
            GroupMember.objects.get(group=self.group, user=self.admin).is_active
        )

        self.auth(self.outsider)
        self.assertEqual(
            self.client.delete(member_detail_url(self.group.id, self.member.id)).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        self.client.force_authenticate(user=None)
        self.assertEqual(
            self.client.delete(member_detail_url(self.group.id, self.member.id)).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_last_admin_cannot_be_removed(self):
        self.auth(self.admin)
        response = self.client.delete(member_detail_url(self.group.id, self.admin.id))
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("admin", response.data["detail"])
        self.assertTrue(
            GroupMember.objects.get(group=self.group, user=self.admin).is_active
        )
        self.assertEqual(
            self.client.get(detail_url(self.group.id)).status_code, status.HTTP_200_OK
        )

    def test_admin_can_be_removed_when_another_admin_exists(self):
        self.auth(self.admin)
        self.client.post(
            members_url(self.group.id),
            {"user_id": self.other.id, "role": "admin"},
            format="json",
        )
        self.assertTrue(GroupMember.objects.get(group=self.group, user=self.other).role == "admin")

        # New admin removes the original admin.
        self.auth(self.other)
        removed = self.client.delete(member_detail_url(self.group.id, self.admin.id))
        self.assertEqual(removed.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(
            GroupMember.objects.get(group=self.group, user=self.admin).is_active
        )

        # Removed admin loses access; remaining admin is now the last admin.
        self.auth(self.admin)
        self.assertEqual(
            self.client.get(detail_url(self.group.id)).status_code, status.HTTP_404_NOT_FOUND
        )
        self.auth(self.other)
        self.assertEqual(
            self.client.delete(member_detail_url(self.group.id, self.other.id)).status_code,
            status.HTTP_400_BAD_REQUEST,
        )


# ---------------------------------------------------------------------------
# Models / services
# ---------------------------------------------------------------------------


class GroupModelAndServiceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user(
            email="admin@example.com", full_name="Ada Admin", password=None
        )
        cls.member = User.objects.create_user(
            email="member@example.com", full_name="Mia Member", password=None
        )

    def make_group(self):
        return services.create_group(
            user=self.admin,
            data={"name": "Model Group", "description": "", "currency": "USD"},
        )

    def test_group_str_and_defaults(self):
        group = Group.objects.create(name="Plain", created_by=self.admin)
        self.assertEqual(str(group), "Plain")
        self.assertEqual(group.currency, "USD")
        self.assertEqual(group.description, "")
        self.assertFalse(group.group_image)
        self.assertIsNotNone(group.created_at)
        self.assertIsNotNone(group.updated_at)

    def test_unique_membership_constraint(self):
        group = self.make_group()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                GroupMember.objects.create(
                    group=group, user=self.admin, role=GroupMember.Role.MEMBER
                )

    def test_role_check_constraint(self):
        group = self.make_group()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                GroupMember.objects.create(
                    group=group, user=self.member, role="owner"
                )

    def test_create_group_service_creates_admin_membership(self):
        group = self.make_group()
        membership = GroupMember.objects.get(group=group, user=self.admin)
        self.assertEqual(membership.role, "admin")
        self.assertTrue(membership.is_active)
        self.assertTrue(services.is_group_admin(group, self.admin))
        self.assertFalse(services.is_group_admin(group, self.member))
        self.assertEqual(services.get_user_role(group, self.admin), "admin")
        self.assertIsNone(services.get_user_role(group, self.member))
        self.assertIsNone(services.get_active_membership(group, None))

        with self.assertRaises(services.GroupAdminRequired):
            services.require_group_admin(group, self.member)

    def test_add_group_member_invalid_role_raises_value_error(self):
        group = self.make_group()
        with self.assertRaises(ValueError):
            services.add_group_member(group=group, user=self.member, role="owner")

    def test_remove_group_member_invalid_id_raises_not_found(self):
        group = self.make_group()
        with self.assertRaises(services.GroupMemberNotFound):
            services.remove_group_member(group=group, target_user_id="not-an-int")

    def test_with_active_members_prefetch_filters_inactive(self):
        group = self.make_group()
        services.add_group_member(group=group, user=self.member)
        GroupMember.objects.filter(group=group, user=self.member).update(is_active=False)

        fetched = Group.objects.with_active_members().get(pk=group.pk)
        self.assertEqual([m.user_id for m in fetched.active_members], [self.admin.id])

    def test_service_update_and_delete_group(self):
        group = self.make_group()
        updated = services.update_group(
            group, {"name": "Updated Name", "description": "Desc", "currency": "EUR"}
        )
        self.assertEqual(updated.name, "Updated Name")
        self.assertEqual(updated.description, "Desc")
        self.assertEqual(updated.currency, "EUR")

        services.delete_group(updated)
        self.assertFalse(Group.objects.filter(pk=group.pk).exists())
        self.assertEqual(GroupMember.objects.count(), 0)

    def test_group_url_names_resolve(self):
        self.assertEqual(reverse("groups:group-list"), "/api/groups/")
        self.assertEqual(reverse("groups:group-detail", args=[5]), "/api/groups/5/")
        self.assertEqual(reverse("groups:group-members", args=[5]), "/api/groups/5/members/")
        self.assertEqual(
            reverse("groups:group-member-detail", args=[5, 9]),
            "/api/groups/5/members/9/",
        )
