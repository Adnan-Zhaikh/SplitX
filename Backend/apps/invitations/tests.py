"""
API, permission, service and model tests for the invitations app (Task 2).

Covers:
* creating QR and manual invitations (admin-only, validation, unique secure
  tokens, invite URLs, PNG QR data URIs, optional email delivery),
* previewing invitations without leaking sensitive data,
* accepting invitations (email restriction, expiry, single use, cancellation,
  duplicate membership, reactivation of removed members, JWT/register flow),
* cancelling invitations (permissions, accepted invitations, idempotency),
* database constraints for token uniqueness, status/type and manual emails.
"""

import base64
import re
from datetime import timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.core import mail
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from apps.groups.models import Group, GroupMember
from apps.groups.services import add_group_member, remove_group_member

from . import services
from .models import Invitation, generate_invitation_token

User = get_user_model()

INVITATIONS_URL = "/api/invitations/"
REGISTER_URL = "/api/auth/register/"
PASSWORD = "Str0ngPass!23"


def retrieve_url(token):
    return f"/api/invitations/{token}/"


def accept_url(token):
    return f"/api/invitations/{token}/accept/"


def cancel_url(invitation_id):
    return f"/api/invitations/{invitation_id}/cancel/"


class InvitationAPITestBase(APITestCase):
    """Shared users, group and helpers for invitation API tests."""

    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user(
            email="admin@example.com", full_name="Ada Admin", password=None
        )
        cls.member = User.objects.create_user(
            email="member@example.com", full_name="Mia Member", password=None
        )
        cls.outsider = User.objects.create_user(
            email="outsider@example.com", full_name="Oscar Outsider", password=None
        )
        cls.invitee = User.objects.create_user(
            email="invitee@example.com", full_name="Ivy Invitee", password=None
        )

    def setUp(self):
        self.group = Group.objects.create(
            name="Trip", description="Shared trip", currency="EUR", created_by=self.admin
        )
        GroupMember.objects.create(
            group=self.group, user=self.admin, role=GroupMember.Role.ADMIN, is_active=True
        )
        GroupMember.objects.create(
            group=self.group, user=self.member, role=GroupMember.Role.MEMBER, is_active=True
        )

    def auth(self, user):
        self.client.force_authenticate(user=user)

    def create_invitation_api(self, **payload):
        payload.setdefault("group", self.group.id)
        return self.client.post(INVITATIONS_URL, payload, format="json")

    def make_invitation(self, **overrides):
        defaults = {
            "group": self.group,
            "invited_by": self.admin,
            "invitation_type": Invitation.InvitationType.QR,
            "status": Invitation.Status.PENDING,
            "expires_at": timezone.now() + timedelta(hours=24),
            "token": generate_invitation_token(),
        }
        defaults.update(overrides)
        return Invitation.objects.create(**defaults)


# ---------------------------------------------------------------------------
# Creation
# ---------------------------------------------------------------------------


class InvitationCreationTests(InvitationAPITestBase):
    def test_create_requires_authentication(self):
        response = self.create_invitation_api()
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(Invitation.objects.count(), 0)

    def test_admin_creates_qr_invitation_with_url_and_qr_code(self):
        self.auth(self.admin)
        response = self.create_invitation_api(invitation_type="qr")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        invitation = Invitation.objects.get()
        self.assertEqual(invitation.group, self.group)
        self.assertEqual(invitation.invited_by, self.admin)
        self.assertEqual(invitation.invitation_type, "qr")
        self.assertEqual(invitation.status, "pending")
        self.assertIsNone(invitation.email)
        self.assertGreater(invitation.expires_at, timezone.now() + timedelta(days=6))

        # Cryptographically strong, URL-safe, unguessable token.
        self.assertGreaterEqual(len(invitation.token), 40)
        self.assertRegex(invitation.token, r"^[A-Za-z0-9_-]+$")
        self.assertEqual(invitation.token, response.data["token"])
        self.assertEqual(response.data["code"], invitation.token)
        self.assertEqual(response.data["id"], invitation.id)
        self.assertEqual(response.data["group"], self.group.id)
        self.assertEqual(response.data["groupId"], self.group.id)
        self.assertEqual(response.data["group_name"], "Trip")
        self.assertEqual(response.data["groupName"], "Trip")
        self.assertEqual(response.data["invited_by"], self.admin.id)
        self.assertEqual(response.data["invitedBy"], self.admin.id)
        self.assertEqual(response.data["inviter"]["name"], "Ada Admin")
        self.assertNotIn("email", response.data["inviter"])
        self.assertEqual(response.data["invitation_type"], "qr")
        self.assertEqual(response.data["invitationType"], "qr")
        self.assertEqual(response.data["status"], "pending")
        self.assertFalse(response.data["is_expired"])
        self.assertFalse(response.data["is_email_restricted"])
        self.assertIn("expires_at", response.data)
        self.assertIn("expiresAt", response.data)
        self.assertIn("createdAt", response.data)

        expected_url = f"http://localhost:3000/invite/{invitation.token}"
        self.assertEqual(response.data["invite_url"], expected_url)
        self.assertEqual(response.data["inviteUrl"], expected_url)

        qr_code = response.data["qr_code"]
        self.assertEqual(qr_code, response.data["qrCode"])
        self.assertTrue(qr_code.startswith("data:image/png;base64,"))
        raw_png = base64.b64decode(qr_code.split(",", 1)[1])
        self.assertEqual(raw_png[:8], b"\x89PNG\r\n\x1a\n")

    def test_qr_is_default_when_no_type_or_email(self):
        self.auth(self.admin)
        response = self.create_invitation_api()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["invitation_type"], "qr")
        self.assertIsNotNone(response.data["qr_code"])

    def test_admin_creates_manual_invitation_by_email(self):
        self.auth(self.admin)
        response = self.create_invitation_api(
            invitation_type="manual", email="  Invitee@Example.COM "
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        invitation = Invitation.objects.get()
        self.assertEqual(invitation.invitation_type, "manual")
        self.assertEqual(invitation.email, "invitee@example.com")
        data = response.data
        self.assertEqual(data["email"], "invitee@example.com")
        self.assertTrue(data["is_email_restricted"])
        self.assertIsNone(data["qr_code"])
        self.assertIsNone(data["qrCode"])
        self.assertEqual(
            data["inviteUrl"],
            f"http://localhost:3000/invite/{invitation.token}",
        )
        self.assertEqual(data["status"], "pending")

    def test_email_only_payload_defaults_to_manual(self):
        self.auth(self.admin)
        response = self.create_invitation_api(email="newperson@example.com")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["invitation_type"], "manual")
        self.assertEqual(response.data["email"], "newperson@example.com")

    def test_qr_invitation_can_optionally_be_email_restricted(self):
        self.auth(self.admin)
        response = self.create_invitation_api(
            invitation_type="QR", email="Invitee@Example.com"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        invitation = Invitation.objects.get()
        self.assertEqual(invitation.invitation_type, "qr")
        self.assertEqual(invitation.email, "invitee@example.com")
        self.assertTrue(response.data["is_email_restricted"])
        self.assertIsNotNone(response.data["qr_code"])

    def test_blank_email_with_explicit_type_behaves_as_no_email(self):
        self.auth(self.admin)
        qr = self.create_invitation_api(invitation_type="qr", email="   ")
        self.assertEqual(qr.status_code, status.HTTP_201_CREATED, qr.data)
        self.assertIsNone(Invitation.objects.get().email)

        manual = self.create_invitation_api(invitation_type="manual", email="")
        self.assertEqual(manual.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", manual.data)
        self.assertEqual(Invitation.objects.count(), 1)

    def test_create_accepts_camel_case_aliases(self):
        self.auth(self.admin)
        response = self.client.post(
            INVITATIONS_URL,
            {"groupId": self.group.id, "invitationType": "MANUAL", "email": "invitee@example.com"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["groupId"], self.group.id)
        self.assertEqual(response.data["invitationType"], "manual")

    def test_tokens_are_unique_across_invitations(self):
        self.auth(self.admin)
        tokens = set()
        for _ in range(8):
            response = self.create_invitation_api(invitation_type="qr")
            self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
            tokens.add(response.data["token"])
        self.assertEqual(len(tokens), 8)
        self.assertEqual(Invitation.objects.values("token").distinct().count(), 8)

    def test_new_unique_token_retries_on_collision(self):
        existing = self.make_invitation(token="duplicate-token")
        with mock.patch(
            "apps.invitations.services.generate_invitation_token",
            side_effect=["duplicate-token", "fresh-token"],
        ):
            invitation = services.create_invitation(
                group=self.group,
                invited_by=self.admin,
                invitation_type=Invitation.InvitationType.QR,
            )
        self.assertEqual(invitation.token, "fresh-token")
        self.assertNotEqual(invitation.token, existing.token)

    def test_create_permissions(self):
        # Non-admin active member cannot create invitations.
        self.auth(self.member)
        member_response = self.create_invitation_api(invitation_type="qr")
        self.assertEqual(member_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(member_response.data["detail"].code, "group_admin_required")

        # Outsider cannot create invitations for a group they do not belong to.
        self.auth(self.outsider)
        outsider_response = self.create_invitation_api(invitation_type="qr")
        self.assertEqual(outsider_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(outsider_response.data["detail"].code, "group_admin_required")

        # A removed admin loses the right to create invitations.
        self.assertEqual(Invitation.objects.count(), 0)

    def test_removed_admin_cannot_create_invitations(self):
        add_group_member(group=self.group, user=self.outsider, role="admin")
        remove_group_member(group=self.group, target_user_id=self.outsider.id)
        self.auth(self.outsider)
        response = self.create_invitation_api(invitation_type="qr")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Invitation.objects.count(), 0)

    def test_additional_admin_can_create_invitations(self):
        add_group_member(group=self.group, user=self.outsider, role="admin")
        self.auth(self.outsider)
        response = self.create_invitation_api(invitation_type="qr")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(Invitation.objects.get().invited_by, self.outsider)

    def test_create_validation_errors(self):
        self.auth(self.admin)
        cases = [
            ({}, "group"),
            ({"group": 999999}, "group"),
            ({"group": "abc"}, "group"),
            ({"group": self.group.id, "invitation_type": "email"}, "invitation_type"),
            ({"group": self.group.id, "invitation_type": "manual"}, "email"),
            ({"group": self.group.id, "invitation_type": "manual", "email": "not-an-email"}, "email"),
            ({"group": self.group.id, "email": "not-an-email"}, "email"),
        ]
        for payload, field in cases:
            with self.subTest(payload=payload):
                response = self.client.post(INVITATIONS_URL, payload, format="json")
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn(field, response.data)
        self.assertEqual(Invitation.objects.count(), 0)

    def test_create_rejects_email_of_active_member(self):
        self.auth(self.admin)
        own_admin = self.create_invitation_api(
            invitation_type="manual", email="admin@example.com"
        )
        self.assertEqual(own_admin.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(own_admin.data["detail"].code, "recipient_already_member")

        member_invite = self.create_invitation_api(
            invitation_type="manual", email="MEMBER@example.com"
        )
        self.assertEqual(member_invite.status_code, status.HTTP_409_CONFLICT)

        qr_restricted = self.create_invitation_api(
            invitation_type="qr", email="member@example.com"
        )
        self.assertEqual(qr_restricted.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(Invitation.objects.count(), 0)

    def test_removed_member_email_can_be_invited_again(self):
        remove_group_member(group=self.group, target_user_id=self.member.id)
        self.auth(self.admin)
        response = self.create_invitation_api(
            invitation_type="manual", email="member@example.com"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(Invitation.objects.count(), 1)

    def test_email_can_be_invited_for_an_unregistered_address(self):
        self.auth(self.admin)
        response = self.create_invitation_api(
            invitation_type="manual", email="brand.new@example.com"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(Invitation.objects.get().email, "brand.new@example.com")

    def test_unsupported_methods_return_405(self):
        self.auth(self.admin)
        self.assertEqual(
            self.client.get(INVITATIONS_URL).status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        self.assertEqual(
            self.client.put(INVITATIONS_URL, {}, format="json").status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        self.assertEqual(
            self.client.delete(INVITATIONS_URL).status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    def test_invite_url_respects_settings(self):
        self.auth(self.admin)
        with override_settings(
            FRONTEND_BASE_URL="https://app.splitx.test/",
            INVITE_LINK_PATH="join/",
        ):
            response = self.create_invitation_api(invitation_type="qr")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        token = response.data["token"]
        self.assertEqual(
            response.data["inviteUrl"], f"https://app.splitx.test/join/{token}"
        )

    @override_settings(INVITATION_EMAIL_ENABLED=True)
    def test_manual_invitation_email_is_sent_when_enabled(self):
        self.auth(self.admin)
        response = self.create_invitation_api(
            invitation_type="manual", email="brand.new@example.com"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(len(mail.outbox), 1)
        sent = mail.outbox[0]
        self.assertEqual(sent.to, ["brand.new@example.com"])
        self.assertIn("Trip", sent.subject)
        self.assertIn("Ada Admin", sent.subject)
        self.assertIn(response.data["inviteUrl"], sent.body)
        self.assertIn("register with this email", sent.body)

    def test_no_email_is_sent_when_disabled(self):
        self.auth(self.admin)
        response = self.create_invitation_api(
            invitation_type="manual", email="brand.new@example.com"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(INVITATION_EMAIL_ENABLED=True)
    def test_qr_invitation_does_not_send_email(self):
        self.auth(self.admin)
        qr = self.create_invitation_api(invitation_type="qr")
        self.assertEqual(qr.status_code, status.HTTP_201_CREATED)
        restricted_qr = self.create_invitation_api(
            invitation_type="qr", email="invitee@example.com"
        )
        self.assertEqual(restricted_qr.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(mail.outbox), 0)


# ---------------------------------------------------------------------------
# Preview
# ---------------------------------------------------------------------------


class InvitationPreviewTests(InvitationAPITestBase):
    def test_preview_requires_authentication(self):
        invitation = self.make_invitation()
        self.assertEqual(
            self.client.get(retrieve_url(invitation.token)).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_preview_unknown_token_returns_404(self):
        self.auth(self.invitee)
        response = self.client.get(retrieve_url("does-not-exist"))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_preview_qr_invitation_for_any_authenticated_user_without_leaks(self):
        invitation = self.make_invitation()
        self.auth(self.outsider)
        response = self.client.get(retrieve_url(invitation.token))
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        data = response.data

        # Raw token and sensitive invitation fields are never echoed back.
        self.assertNotIn("token", data)
        self.assertNotIn("code", data)
        self.assertIsNone(data["email"])
        self.assertNotIn("invite_url", data)
        self.assertNotIn("inviteUrl", data)
        self.assertNotIn("qr_code", data)

        self.assertEqual(data["id"], invitation.id)
        self.assertEqual(data["groupId"], self.group.id)
        self.assertEqual(data["group"]["id"], self.group.id)
        self.assertEqual(data["group"]["name"], "Trip")
        self.assertEqual(data["group"]["currency"], "EUR")
        self.assertEqual(data["group"]["member_count"], 2)
        self.assertNotIn("members", data["group"])
        self.assertEqual(data["invitation_type"], "qr")
        self.assertEqual(data["status"], "pending")
        self.assertFalse(data["is_expired"])
        self.assertFalse(data["is_email_restricted"])
        self.assertTrue(data["can_accept"])

        self.assertEqual(data["inviter"]["name"], "Ada Admin")
        self.assertNotIn("email", data["inviter"])
        self.assertEqual(data["invited_by"], self.admin.id)
        self.assertEqual(data["invitedBy"], self.admin.id)
        self.assertIn("expiresAt", data)
        self.assertIn("createdAt", data)

    def test_preview_masks_restricted_email_except_for_matching_user(self):
        invitation = self.make_invitation(
            invitation_type=Invitation.InvitationType.MANUAL,
            email="invitee@example.com",
        )

        self.auth(self.invitee)
        own = self.client.get(retrieve_url(invitation.token))
        self.assertEqual(own.status_code, status.HTTP_200_OK)
        self.assertEqual(own.data["email"], "invitee@example.com")
        self.assertTrue(own.data["is_email_restricted"])
        self.assertTrue(own.data["can_accept"])

        self.auth(self.outsider)
        masked = self.client.get(retrieve_url(invitation.token))
        self.assertEqual(masked.status_code, status.HTTP_200_OK)
        self.assertEqual(masked.data["email"], "i***@example.com")
        self.assertTrue(masked.data["is_email_restricted"])
        self.assertFalse(masked.data["can_accept"])
        self.assertNotIn("invitee@example.com", str(masked.data))

    def test_preview_reflects_non_acceptable_states(self):
        self.auth(self.invitee)

        # Already a member via another invitation / manual add.
        add_group_member(group=self.group, user=self.invitee)
        member_invite = self.make_invitation()
        member_preview = self.client.get(retrieve_url(member_invite.token))
        self.assertFalse(member_preview.data["can_accept"])
        self.assertEqual(member_preview.data["status"], "pending")

        # Expired invitation is lazily persisted as expired.
        expired = self.make_invitation(expires_at=timezone.now() - timedelta(minutes=5))
        expired_preview = self.client.get(retrieve_url(expired.token))
        self.assertEqual(expired_preview.data["status"], "expired")
        self.assertTrue(expired_preview.data["is_expired"])
        self.assertFalse(expired_preview.data["can_accept"])
        expired.refresh_from_db()
        self.assertEqual(expired.status, "expired")

        # Cancelled invitation.
        cancelled = self.make_invitation(status=Invitation.Status.CANCELLED)
        cancelled_preview = self.client.get(retrieve_url(cancelled.token))
        self.assertEqual(cancelled_preview.data["status"], "cancelled")
        self.assertFalse(cancelled_preview.data["can_accept"])

        # Accepted invitation.
        accepted = self.make_invitation(status=Invitation.Status.ACCEPTED)
        accepted_preview = self.client.get(retrieve_url(accepted.token))
        self.assertEqual(accepted_preview.data["status"], "accepted")
        self.assertFalse(accepted_preview.data["can_accept"])

    def test_preview_does_not_extend_expiry_of_valid_invitation(self):
        invitation = self.make_invitation()
        original_expiry = invitation.expires_at
        self.auth(self.outsider)
        self.client.get(retrieve_url(invitation.token))
        invitation.refresh_from_db()
        self.assertEqual(invitation.expires_at, original_expiry)
        self.assertEqual(invitation.status, "pending")


# ---------------------------------------------------------------------------
# Accept
# ---------------------------------------------------------------------------


class InvitationAcceptTests(InvitationAPITestBase):
    def test_accept_requires_authentication(self):
        invitation = self.make_invitation()
        response = self.client.post(accept_url(invitation.token), {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        invitation.refresh_from_db()
        self.assertEqual(invitation.status, "pending")
        self.assertFalse(
            GroupMember.objects.filter(group=self.group, user=self.invitee).exists()
        )

    def test_accept_unknown_token_returns_404(self):
        self.auth(self.invitee)
        response = self.client.post(accept_url("missing-token"), {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_any_authenticated_user_can_accept_qr_invitation(self):
        invitation = self.make_invitation()
        self.auth(self.invitee)
        response = self.client.post(accept_url(invitation.token), {}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        invitation.refresh_from_db()
        self.assertEqual(invitation.status, "accepted")

        membership = GroupMember.objects.get(group=self.group, user=self.invitee)
        self.assertEqual(membership.role, GroupMember.Role.MEMBER)
        self.assertTrue(membership.is_active)

        data = response.data
        self.assertIn("accepted", data["detail"].lower())
        self.assertEqual(data["invitation"]["status"], "accepted")
        self.assertNotIn("token", data["invitation"])
        self.assertEqual(data["membership"]["user_id"], self.invitee.id)
        self.assertEqual(data["membership"]["group"], self.group.id)
        self.assertEqual(data["membership"]["role"], "member")
        self.assertEqual(data["group"]["id"], self.group.id)
        self.assertEqual(data["group"]["role"], "member")
        self.assertEqual(data["group"]["member_count"], 3)
        self.assertEqual(
            {m["user_id"] for m in data["group"]["members"]},
            {self.admin.id, self.member.id, self.invitee.id},
        )

        # New member sees the group in list/detail.
        detail = self.client.get(f"/api/groups/{self.group.id}/")
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        groups = self.client.get("/api/groups/")
        self.assertIn(self.group.id, [g["id"] for g in groups.data])

    def test_accept_email_restricted_manual_invitation(self):
        invitation = self.make_invitation(
            invitation_type=Invitation.InvitationType.MANUAL,
            email="invitee@example.com",
        )
        self.auth(self.invitee)
        response = self.client.post(accept_url(invitation.token), {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        invitation.refresh_from_db()
        self.assertEqual(invitation.status, "accepted")
        self.assertTrue(
            GroupMember.objects.get(group=self.group, user=self.invitee).is_active
        )

    def test_email_check_is_case_insensitive(self):
        invitation = self.make_invitation(
            invitation_type=Invitation.InvitationType.MANUAL,
            email="INVITEE@Example.COM",
        )
        self.auth(self.invitee)
        response = self.client.post(accept_url(invitation.token), {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)

    def test_email_mismatch_is_forbidden_and_does_not_consume_invitation(self):
        invitation = self.make_invitation(
            invitation_type=Invitation.InvitationType.MANUAL,
            email="invitee@example.com",
        )
        self.auth(self.outsider)
        response = self.client.post(accept_url(invitation.token), {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data["detail"].code, "invitation_email_mismatch")
        invitation.refresh_from_db()
        self.assertEqual(invitation.status, "pending")
        self.assertFalse(
            GroupMember.objects.filter(group=self.group, user=self.outsider).exists()
        )

        # The intended recipient can still accept afterwards.
        self.auth(self.invitee)
        ok = self.client.post(accept_url(invitation.token), {}, format="json")
        self.assertEqual(ok.status_code, status.HTTP_200_OK, ok.data)

    def test_qr_invitation_without_email_accepts_any_user_only_once(self):
        invitation = self.make_invitation()
        self.auth(self.invitee)
        first = self.client.post(accept_url(invitation.token), {}, format="json")
        self.assertEqual(first.status_code, status.HTTP_200_OK, first.data)

        # Same user retrying the token -> already accepted.
        second = self.client.post(accept_url(invitation.token), {}, format="json")
        self.assertEqual(second.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(second.data["detail"].code, "invitation_already_accepted")

        # A different user cannot reuse an accepted token either.
        self.auth(self.outsider)
        third = self.client.post(accept_url(invitation.token), {}, format="json")
        self.assertEqual(third.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(third.data["detail"].code, "invitation_already_accepted")
        self.assertFalse(
            GroupMember.objects.filter(group=self.group, user=self.outsider).exists()
        )
        self.assertEqual(
            GroupMember.objects.filter(group=self.group, user=self.invitee).count(), 1
        )

    def test_cancelled_invitation_cannot_be_accepted(self):
        invitation = self.make_invitation(status=Invitation.Status.CANCELLED)
        self.auth(self.invitee)
        response = self.client.post(accept_url(invitation.token), {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(response.data["detail"].code, "invitation_cancelled")
        invitation.refresh_from_db()
        self.assertEqual(invitation.status, "cancelled")
        self.assertFalse(
            GroupMember.objects.filter(group=self.group, user=self.invitee).exists()
        )

    def test_expired_pending_invitation_returns_410_and_is_marked_expired(self):
        invitation = self.make_invitation(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
        self.auth(self.invitee)
        response = self.client.post(accept_url(invitation.token), {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_410_GONE)
        self.assertEqual(response.data["detail"].code, "invitation_expired")
        invitation.refresh_from_db()
        self.assertEqual(invitation.status, "expired")
        self.assertFalse(
            GroupMember.objects.filter(group=self.group, user=self.invitee).exists()
        )

        # Retrying an already-expired invitation also returns 410.
        retry = self.client.post(accept_url(invitation.token), {}, format="json")
        self.assertEqual(retry.status_code, status.HTTP_410_GONE)
        self.assertEqual(retry.data["detail"].code, "invitation_expired")

    def test_explicitly_expired_invitation_cannot_be_accepted(self):
        invitation = self.make_invitation(status=Invitation.Status.EXPIRED)
        self.auth(self.invitee)
        response = self.client.post(accept_url(invitation.token), {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_410_GONE)

    def test_expiry_boundary_is_enforced(self):
        invitation = self.make_invitation(
            expires_at=timezone.now() - timedelta(microseconds=1)
        )
        self.auth(self.invitee)
        response = self.client.post(accept_url(invitation.token), {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_410_GONE)

    def test_existing_active_member_cannot_accept_again(self):
        invitation = self.make_invitation()
        self.auth(self.member)
        response = self.client.post(accept_url(invitation.token), {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(response.data["detail"].code, "already_group_member")
        invitation.refresh_from_db()
        self.assertEqual(invitation.status, "pending")
        self.assertEqual(
            GroupMember.objects.filter(group=self.group, user=self.member).count(), 1
        )

    def test_removed_member_accepting_reactivates_existing_membership_row(self):
        original = GroupMember.objects.get(group=self.group, user=self.member)
        original_pk = original.pk
        remove_group_member(group=self.group, target_user_id=self.member.id)
        original.refresh_from_db()
        self.assertFalse(original.is_active)

        invitation = self.make_invitation()
        self.auth(self.member)
        response = self.client.post(accept_url(invitation.token), {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["membership"]["id"], original_pk)
        self.assertEqual(response.data["membership"]["role"], "member")

        original.refresh_from_db()
        self.assertTrue(original.is_active)
        self.assertEqual(original.role, GroupMember.Role.MEMBER)
        self.assertEqual(
            GroupMember.objects.filter(group=self.group, user=self.member).count(), 1
        )

        # Re-activated user regains access to the group.
        self.assertEqual(
            self.client.get(f"/api/groups/{self.group.id}/").status_code,
            status.HTTP_200_OK,
        )

    def test_removed_admin_accepting_invitation_returns_as_regular_member(self):
        add_group_member(group=self.group, user=self.outsider, role="admin")
        remove_group_member(group=self.group, target_user_id=self.outsider.id)

        invitation = self.make_invitation()
        self.auth(self.outsider)
        response = self.client.post(accept_url(invitation.token), {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        membership = GroupMember.objects.get(group=self.group, user=self.outsider)
        self.assertTrue(membership.is_active)
        self.assertEqual(membership.role, GroupMember.Role.MEMBER)

    def test_accept_works_with_jwt_after_registering_with_invited_email(self):
        self.auth(self.admin)
        created = self.create_invitation_api(
            invitation_type="manual", email="newbie@example.com"
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        token = created.data["token"]
        invite_url = created.data["inviteUrl"]
        self.assertTrue(invite_url.endswith(token))

        # A guest registers with the invited email and receives an access token.
        self.client.force_authenticate(user=None)
        registered = self.client.post(
            REGISTER_URL,
            {"name": "New Bie", "email": "newbie@example.com", "password": PASSWORD},
            format="json",
        )
        self.assertEqual(registered.status_code, status.HTTP_201_CREATED, registered.data)
        access = registered.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")

        preview = self.client.get(retrieve_url(token))
        self.assertEqual(preview.status_code, status.HTTP_200_OK, preview.data)
        self.assertEqual(preview.data["email"], "newbie@example.com")
        self.assertTrue(preview.data["can_accept"])
        self.assertNotIn("token", preview.data)

        accepted = self.client.post(accept_url(token), {}, format="json")
        self.assertEqual(accepted.status_code, status.HTTP_200_OK, accepted.data)
        new_user = User.objects.get(email="newbie@example.com")
        self.assertEqual(accepted.data["membership"]["user_id"], new_user.id)
        self.assertEqual(accepted.data["group"]["member_count"], 3)
        self.assertTrue(
            GroupMember.objects.get(group=self.group, user=new_user).is_active
        )

    def test_accept_response_never_exposes_invitation_token(self):
        invitation = self.make_invitation()
        self.auth(self.invitee)
        response = self.client.post(accept_url(invitation.token), {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertNotIn("token", response.data["invitation"])
        self.assertNotIn(invitation.token, str(response.data))


# ---------------------------------------------------------------------------
# Cancel
# ---------------------------------------------------------------------------


class InvitationCancelTests(InvitationAPITestBase):
    def test_cancel_requires_authentication(self):
        invitation = self.make_invitation()
        response = self.client.post(cancel_url(invitation.id), {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        invitation.refresh_from_db()
        self.assertEqual(invitation.status, "pending")

    def test_admin_can_cancel_pending_invitation(self):
        invitation = self.make_invitation()
        self.auth(self.admin)
        response = self.client.post(cancel_url(invitation.id), {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["id"], invitation.id)
        self.assertEqual(response.data["status"], "cancelled")
        invitation.refresh_from_db()
        self.assertEqual(invitation.status, "cancelled")

        # Cancelled invitations can no longer be accepted or used again.
        self.auth(self.invitee)
        accept = self.client.post(accept_url(invitation.token), {}, format="json")
        self.assertEqual(accept.status_code, status.HTTP_409_CONFLICT)
        self.assertFalse(
            GroupMember.objects.filter(group=self.group, user=self.invitee).exists()
        )

    def test_cancel_is_idempotent(self):
        invitation = self.make_invitation()
        self.auth(self.admin)
        first = self.client.post(cancel_url(invitation.id), {}, format="json")
        second = self.client.post(cancel_url(invitation.id), {}, format="json")
        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(second.status_code, status.HTTP_200_OK, second.data)
        self.assertEqual(second.data["status"], "cancelled")

    def test_cancel_expired_pending_invitation_marks_it_cancelled(self):
        invitation = self.make_invitation(expires_at=timezone.now() - timedelta(hours=1))
        self.auth(self.admin)
        response = self.client.post(cancel_url(invitation.id), {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["status"], "cancelled")
        invitation.refresh_from_db()
        self.assertEqual(invitation.status, "cancelled")

    def test_accepted_invitation_cannot_be_cancelled(self):
        invitation = self.make_invitation()
        self.auth(self.invitee)
        accepted = self.client.post(accept_url(invitation.token), {}, format="json")
        self.assertEqual(accepted.status_code, status.HTTP_200_OK)

        self.auth(self.admin)
        response = self.client.post(cancel_url(invitation.id), {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(response.data["detail"].code, "invitation_not_cancellable")
        invitation.refresh_from_db()
        self.assertEqual(invitation.status, "accepted")
        self.assertTrue(
            GroupMember.objects.get(group=self.group, user=self.invitee).is_active
        )

    def test_cancel_unknown_invitation_returns_404(self):
        self.auth(self.admin)
        self.assertEqual(
            self.client.post(cancel_url(999999), {}, format="json").status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_non_admin_cannot_cancel_invitations(self):
        invitation = self.make_invitation()
        self.auth(self.member)
        response = self.client.post(cancel_url(invitation.id), {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data["detail"].code, "group_admin_required")

        self.auth(self.outsider)
        outsider_response = self.client.post(cancel_url(invitation.id), {}, format="json")
        self.assertEqual(outsider_response.status_code, status.HTTP_403_FORBIDDEN)

        invitation.refresh_from_db()
        self.assertEqual(invitation.status, "pending")

    def test_another_admin_can_cancel_invitation(self):
        add_group_member(group=self.group, user=self.outsider, role="admin")
        invitation = self.make_invitation()
        self.auth(self.outsider)
        response = self.client.post(cancel_url(invitation.id), {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["status"], "cancelled")

    def test_removed_admin_cannot_cancel_invitation(self):
        add_group_member(group=self.group, user=self.outsider, role="admin")
        invitation = self.make_invitation()
        remove_group_member(group=self.group, target_user_id=self.outsider.id)
        self.auth(self.outsider)
        response = self.client.post(cancel_url(invitation.id), {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        invitation.refresh_from_db()
        self.assertEqual(invitation.status, "pending")

    def test_unsupported_methods_on_invitation_routes(self):
        invitation = self.make_invitation()
        self.auth(self.admin)
        self.assertEqual(
            self.client.get(cancel_url(invitation.id)).status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        self.assertEqual(
            self.client.get(accept_url(invitation.token)).status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        self.assertEqual(
            self.client.delete(retrieve_url(invitation.token)).status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )


# ---------------------------------------------------------------------------
# Models / services
# ---------------------------------------------------------------------------


class InvitationModelAndServiceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user(
            email="admin@example.com", full_name="Ada Admin", password=None
        )
        cls.invitee = User.objects.create_user(
            email="invitee@example.com", full_name="Ivy Invitee", password=None
        )
        cls.group = Group.objects.create(name="Model Group", created_by=cls.admin)
        GroupMember.objects.create(
            group=cls.group, user=cls.admin, role=GroupMember.Role.ADMIN, is_active=True
        )

    def make_invitation(self, **overrides):
        defaults = {
            "group": self.group,
            "invited_by": self.admin,
            "expires_at": timezone.now() + timedelta(hours=1),
        }
        defaults.update(overrides)
        return Invitation.objects.create(**defaults)

    def test_generated_tokens_are_secure_and_unique(self):
        tokens = {generate_invitation_token() for _ in range(50)}
        self.assertEqual(len(tokens), 50)
        for token in tokens:
            self.assertGreaterEqual(len(token), 40)
            self.assertTrue(re.fullmatch(r"[A-Za-z0-9_-]+", token))

    def test_defaults_status_type_and_token(self):
        invitation = self.make_invitation()
        self.assertEqual(invitation.status, Invitation.Status.PENDING)
        self.assertEqual(invitation.invitation_type, Invitation.InvitationType.QR)
        self.assertIsNone(invitation.email)
        self.assertTrue(invitation.token)
        self.assertIsNotNone(invitation.created_at)
        self.assertIn("Model Group", str(invitation))

    def test_unique_token_constraint(self):
        self.make_invitation(token="fixed-token")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.make_invitation(token="fixed-token")

    def test_status_check_constraint(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.make_invitation(status="revoked")

    def test_invitation_type_check_constraint(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.make_invitation(invitation_type="email")

    def test_manual_invitation_requires_email_constraint(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.make_invitation(
                    invitation_type=Invitation.InvitationType.MANUAL, email=None
                )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.make_invitation(
                    invitation_type=Invitation.InvitationType.MANUAL, email=""
                )

    def test_qr_invitation_without_email_is_allowed(self):
        invitation = self.make_invitation(
            invitation_type=Invitation.InvitationType.QR, email=None
        )
        self.assertIsNone(invitation.email)

    def test_is_expired_property(self):
        future = self.make_invitation(expires_at=timezone.now() + timedelta(hours=1))
        past = self.make_invitation(expires_at=timezone.now() - timedelta(seconds=1))
        marked = self.make_invitation(status=Invitation.Status.EXPIRED)
        accepted_past = self.make_invitation(
            status=Invitation.Status.ACCEPTED,
            expires_at=timezone.now() - timedelta(hours=1),
        )
        self.assertFalse(future.is_expired)
        self.assertTrue(past.is_expired)
        self.assertTrue(marked.is_expired)
        # Accepted/cancelled invitations keep their terminal status, not expired.
        self.assertEqual(services.effective_status(accepted_past), "accepted")

    def test_create_service_requires_email_for_manual(self):
        with self.assertRaises(ValueError):
            services.create_invitation(
                group=self.group,
                invited_by=self.admin,
                invitation_type=Invitation.InvitationType.MANUAL,
                email=None,
            )

    def test_cancel_service_unknown_id_raises_not_found(self):
        with self.assertRaises(services.InvitationNotFound):
            services.cancel_invitation(user=self.admin, invitation_id=999999)

    def test_create_service_rejects_existing_member_email(self):
        with self.assertRaises(services.RecipientAlreadyMember):
            services.create_invitation(
                group=self.group,
                invited_by=self.admin,
                invitation_type=Invitation.InvitationType.MANUAL,
                email="ADMIN@example.com",
            )
        with self.assertRaises(services.RecipientAlreadyMember):
            services.create_invitation(
                group=self.group,
                invited_by=self.admin,
                invitation_type=Invitation.InvitationType.MANUAL,
                email="admin@example.com",
            )
        self.assertEqual(Invitation.objects.count(), 0)

    def test_mask_email_handles_edge_cases(self):
        self.assertEqual(services.mask_email("alex@example.com"), "a***@example.com")
        self.assertEqual(services.mask_email("A@b.co"), "A***@b.co")
        self.assertEqual(services.mask_email("@example.com"), "***@example.com")
        self.assertEqual(services.mask_email(""), "***")
        self.assertEqual(services.mask_email("not-an-email"), "***")
        self.assertEqual(services.mask_email(None), "***")

    def test_build_invite_url_normalises_slashes(self):
        with override_settings(FRONTEND_BASE_URL="https://x.test", INVITE_LINK_PATH="invite/"):
            self.assertEqual(
                services.build_invite_url("abc"), "https://x.test/invite/abc"
            )
        with override_settings(FRONTEND_BASE_URL="https://x.test/", INVITE_LINK_PATH="/invite/"):
            self.assertEqual(
                services.build_invite_url("abc"), "https://x.test/invite/abc"
            )
        with override_settings(FRONTEND_BASE_URL="https://x.test", INVITE_LINK_PATH="/join"):
            self.assertEqual(
                services.build_invite_url("abc"), "https://x.test/join/abc"
            )

    def test_invite_url_names_resolve(self):
        self.assertEqual(reverse("invitations:invitation-create"), "/api/invitations/")
        self.assertEqual(
            reverse("invitations:invitation-detail", args=["abc"]),
            "/api/invitations/abc/",
        )
        self.assertEqual(
            reverse("invitations:invitation-accept", args=["abc"]),
            "/api/invitations/abc/accept/",
        )
        self.assertEqual(
            reverse("invitations:invitation-cancel", args=[5]),
            "/api/invitations/5/cancel/",
        )
