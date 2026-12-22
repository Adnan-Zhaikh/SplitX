"""
API and model tests for the SplitX accounts app (Task 1).

Run with:
    python manage.py test apps.accounts -v 2

PostgreSQL is the production database; to run tests locally without a
PostgreSQL server, select SQLite through environment variables (see README or
the Task 1 report):

    DB_ENGINE=sqlite3 DB_NAME=:memory: python manage.py test apps.accounts
"""

import tempfile
from io import BytesIO

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import TestCase
from PIL import Image
from rest_framework import status
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from .models import UserSettings

User = get_user_model()

REGISTER_URL = "/api/auth/register/"
LOGIN_URL = "/api/auth/login/"
LOGOUT_URL = "/api/auth/logout/"
REFRESH_URL = "/api/auth/token/refresh/"
PROFILE_URL = "/api/auth/profile/"
CHANGE_PASSWORD_URL = "/api/auth/change-password/"
SETTINGS_URL = "/api/auth/settings/"
DELETE_ACCOUNT_URL = "/api/auth/delete-account/"

PASSWORD = "Str0ngPass!23"
NEW_PASSWORD = "N3wStr0ng!Pass"


def make_image_file(name="avatar.png", content_type="image/png"):
    buffer = BytesIO()
    image_format = "PNG" if content_type == "image/png" else "JPEG"
    Image.new("RGB", (32, 32), (16, 185, 129)).save(buffer, format=image_format)
    return SimpleUploadedFile(name, buffer.getvalue(), content_type=content_type)


def make_raw_image_file(name, image_format, content_type, padding_bytes=0):
    """Create an image in any Pillow format, optionally padded past the size cap."""
    buffer = BytesIO()
    Image.new("RGB", (32, 32), (16, 185, 129)).save(buffer, format=image_format)
    data = buffer.getvalue() + (b"\x00" * padding_bytes)
    return SimpleUploadedFile(name, data, content_type=content_type)


class AccountAPITestCase(APITestCase):
    """Shared helpers for the account API tests."""

    def register(self, **overrides):
        payload = {
            "name": "Alex Morgan",
            "email": "alex@example.com",
            "password": PASSWORD,
        }
        # ``HTTP_*`` keyword arguments are request headers, not JSON fields.
        headers = {key: overrides.pop(key) for key in list(overrides) if key.startswith("HTTP_")}
        payload.update(overrides)
        return self.client.post(REGISTER_URL, payload, format="json", **headers)

    def create_user(self, **overrides):
        data = {
            "email": "alex@example.com",
            "password": PASSWORD,
            "full_name": "Alex Morgan",
        }
        data.update(overrides)
        return User.objects.create_user(**data)

    def login(self, email="alex@example.com", password=PASSWORD, **extra):
        return self.client.post(
            LOGIN_URL,
            {"email": email, "password": password},
            format="json",
            **extra,
        )

    def bearer(self, access):
        return {"HTTP_AUTHORIZATION": f"Bearer {access}"}

    def login_and_get_access(self, email="alex@example.com", password=PASSWORD):
        response = self.login(email=email, password=password)
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        return response.data["access"]

    def tokens_from_cookies(self, response):
        refresh = response.cookies[settings.JWT_REFRESH_COOKIE_NAME].value
        csrf = response.cookies[settings.JWT_CSRF_COOKIE_NAME].value
        return refresh, csrf


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------


class RegistrationTests(AccountAPITestCase):
    def test_register_creates_user_returns_tokens_and_sets_cookies(self):
        response = self.register(email="Alex@Example.COM")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertIn("access", response.data)
        self.assertEqual(response.data["token_type"], "Bearer")
        self.assertGreater(response.data["expires_in"], 0)
        # Refresh token is delivered only through the HttpOnly cookie by default.
        self.assertNotIn("refresh", response.data)

        user = User.objects.get()
        self.assertEqual(user.email, "alex@example.com")
        self.assertEqual(user.full_name, "Alex Morgan")
        self.assertTrue(user.username)
        self.assertTrue(user.check_password(PASSWORD))
        self.assertNotEqual(user.password, PASSWORD)
        self.assertTrue(user.is_active)
        # A settings row is created automatically with sensible defaults.
        self.assertEqual(user.settings.currency, UserSettings.Currency.USD)

        body_user = response.data["user"]
        self.assertEqual(body_user["email"], "alex@example.com")
        self.assertEqual(body_user["name"], "Alex Morgan")
        self.assertEqual(body_user["full_name"], "Alex Morgan")
        self.assertIn("avatarUrl", body_user)
        self.assertIsNone(body_user["avatarUrl"])
        self.assertNotIn("password", body_user)

        refresh_cookie = response.cookies[settings.JWT_REFRESH_COOKIE_NAME]
        self.assertTrue(bool(refresh_cookie["httponly"]))
        self.assertEqual(refresh_cookie["path"], "/api/auth/")
        self.assertEqual(refresh_cookie["samesite"], "Lax")

        csrf_cookie = response.cookies[settings.JWT_CSRF_COOKIE_NAME]
        self.assertFalse(bool(csrf_cookie["httponly"]))
        self.assertEqual(csrf_cookie["path"], "/")

        # The access token works immediately.
        profile = self.client.get(PROFILE_URL, **self.bearer(response.data["access"]))
        self.assertEqual(profile.status_code, status.HTTP_200_OK)

    def test_register_returns_refresh_token_in_body_for_non_browser_clients(self):
        response = self.register(HTTP_X_TOKEN_DELIVERY="body")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("refresh", response.data)
        # Both tokens belong to the newly created user (SimpleJWT mints a fresh
        # access token with its own jti on every ``refresh.access_token`` call,
        # so compare identities via the decoded tokens rather than strings).
        from rest_framework_simplejwt.tokens import AccessToken

        user = User.objects.get(email="alex@example.com")
        refresh = RefreshToken(response.data["refresh"])
        access = AccessToken(response.data["access"])
        self.assertEqual(str(refresh["user_id"]), str(user.id))
        self.assertEqual(str(access["user_id"]), str(user.id))
        self.assertEqual(access["token_type"], "access")

    def test_register_generates_unique_usernames_for_same_local_part(self):
        first = self.register(email="alex@one.example")
        second = self.register(email="alex@two.example")

        self.assertEqual(first.status_code, status.HTTP_201_CREATED, first.data)
        self.assertEqual(second.status_code, status.HTTP_201_CREATED, second.data)
        usernames = set(User.objects.values_list("username", flat=True))
        self.assertEqual(len(usernames), 2)
        self.assertIn("alex", usernames)

    def test_register_accepts_full_name_alias_username_and_phone(self):
        response = self.client.post(
            REGISTER_URL,
            {
                "full_name": "Jordan Lee",
                "username": "jordan_lee",
                "phone_number": "+1 (555) 010-9999",
                "email": "jordan@example.com",
                "password": PASSWORD,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        user = User.objects.get(email="jordan@example.com")
        self.assertEqual(user.full_name, "Jordan Lee")
        self.assertEqual(user.username, "jordan_lee")
        self.assertEqual(user.phone_number, "+1 (555) 010-9999")
        self.assertEqual(response.data["user"]["name"], "Jordan Lee")
        self.assertEqual(response.data["user"]["phone"], "+1 (555) 010-9999")

    def test_register_rejects_duplicate_email_case_insensitively(self):
        self.register()
        response = self.register(email="ALEX@example.com")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data)
        self.assertEqual(User.objects.count(), 1)

    def test_register_rejects_duplicate_username(self):
        self.register(email="first@example.com", username="taken")
        response = self.register(email="second@example.com", username="TAKEN")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("username", response.data)

    def test_register_missing_fields_returns_field_errors(self):
        response = self.client.post(REGISTER_URL, {}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", response.data)
        self.assertIn("email", response.data)
        self.assertIn("password", response.data)
        self.assertEqual(User.objects.count(), 0)

    def test_register_rejects_invalid_email(self):
        response = self.register(email="not-an-email")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data)

    def test_register_rejects_weak_or_common_passwords(self):
        for weak in ("short1", "12345678", "password", "alex@example.com1"):
            with self.subTest(password=weak):
                response = self.register(email="weak@example.com", password=weak)
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("password", response.data)
        self.assertEqual(User.objects.count(), 0)

    def test_register_validates_optional_password_confirmation(self):
        response = self.register(
            password_confirm="DifferentPass1!", email="mismatch@example.com"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password_confirm", response.data)
        self.assertEqual(User.objects.count(), 0)

    def test_register_accepts_password_confirmation_alias(self):
        payload = {
            "name": "Confirm User",
            "email": "confirm@example.com",
            "password": PASSWORD,
            "confirm_password": PASSWORD,
        }
        response = self.client.post(REGISTER_URL, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)

    def test_register_ignores_stale_bearer_token(self):
        response = self.register(
            email="fresh@example.com",
            HTTP_AUTHORIZATION="Bearer stale.invalid.token",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------


class LoginTests(AccountAPITestCase):
    def setUp(self):
        self.user = self.create_user()

    def test_login_success_with_case_insensitive_email(self):
        response = self.login(email="ALEX@Example.com")

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertIn("access", response.data)
        self.assertNotIn("refresh", response.data)
        self.assertEqual(response.data["user"]["email"], "alex@example.com")
        self.assertEqual(response.data["user"]["name"], "Alex Morgan")

        self.assertIn(settings.JWT_REFRESH_COOKIE_NAME, response.cookies)
        self.assertIn(settings.JWT_CSRF_COOKIE_NAME, response.cookies)

        self.user.refresh_from_db()
        self.assertIsNotNone(self.user.last_login)

        profile = self.client.get(PROFILE_URL, **self.bearer(response.data["access"]))
        self.assertEqual(profile.status_code, status.HTTP_200_OK)

    def test_login_with_body_delivery_returns_refresh_token(self):
        response = self.login(HTTP_X_TOKEN_DELIVERY="body")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("refresh", response.data)

    def test_login_wrong_password_returns_401_without_tokens(self):
        response = self.login(password="WrongPassword1!")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data["detail"], "Invalid email or password.")
        self.assertNotIn("access", response.data)
        self.assertNotIn(settings.JWT_REFRESH_COOKIE_NAME, response.cookies)

    def test_login_unknown_email_returns_same_generic_error(self):
        response = self.login(email="nobody@example.com")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data["detail"], "Invalid email or password.")

    def test_login_inactive_user_is_rejected(self):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])

        response = self.login()

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data["detail"], "Invalid email or password.")

    def test_login_missing_or_invalid_fields_returns_400(self):
        missing = self.client.post(LOGIN_URL, {}, format="json")
        self.assertEqual(missing.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", missing.data)
        self.assertIn("password", missing.data)

        malformed = self.login(email="not-an-email")
        self.assertEqual(malformed.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", malformed.data)

    def test_login_ignores_stale_bearer_token(self):
        response = self.login(HTTP_AUTHORIZATION="Bearer stale.invalid.token")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)

    def test_public_auth_endpoints_reject_wrong_methods(self):
        self.assertEqual(self.client.get(LOGIN_URL).status_code, 405)
        self.assertEqual(self.client.get(REGISTER_URL).status_code, 405)
        self.assertEqual(self.client.get(LOGOUT_URL).status_code, 405)


# ---------------------------------------------------------------------------
# Profile
# ---------------------------------------------------------------------------


class ProfileTests(AccountAPITestCase):
    def setUp(self):
        self.user = self.create_user()
        self.access = self.login_and_get_access()
        self.auth = self.bearer(self.access)

    def test_profile_requires_authentication(self):
        self.assertEqual(self.client.get(PROFILE_URL).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(
            self.client.patch(PROFILE_URL, {"name": "No Auth"}, format="json").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_invalid_access_token_is_rejected(self):
        response = self.client.get(PROFILE_URL, **self.bearer("not.a.valid.token"))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_get_profile_returns_expected_fields(self):
        response = self.client.get(PROFILE_URL, **self.auth)

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        data = response.data
        self.assertEqual(str(data["id"]), str(self.user.id))
        self.assertEqual(data["email"], "alex@example.com")
        self.assertEqual(data["full_name"], "Alex Morgan")
        self.assertEqual(data["name"], "Alex Morgan")
        self.assertEqual(data["phone_number"], "")
        self.assertEqual(data["phone"], "")
        self.assertIsNone(data["profile_picture"])
        self.assertIsNone(data["avatar_url"])
        self.assertIsNone(data["avatarUrl"])
        self.assertIn("joinedAt", data)
        self.assertIn("date_joined", data)
        self.assertNotIn("password", data)

    def test_patch_profile_updates_name_email_and_phone(self):
        response = self.client.patch(
            PROFILE_URL,
            {
                "name": "Alexandra Morgan",
                "email": "ALEXANDRA@Example.com",
                "phone": "+1 (555) 010-9999",
            },
            format="json",
            **self.auth,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.user.refresh_from_db()
        self.assertEqual(self.user.full_name, "Alexandra Morgan")
        self.assertEqual(self.user.email, "alexandra@example.com")
        self.assertEqual(self.user.phone_number, "+1 (555) 010-9999")
        self.assertEqual(response.data["name"], "Alexandra Morgan")
        self.assertEqual(response.data["email"], "alexandra@example.com")
        self.assertEqual(response.data["phone"], "+1 (555) 010-9999")

    def test_patch_profile_accepts_canonical_field_names(self):
        response = self.client.patch(
            PROFILE_URL,
            {
                "full_name": "Canonical Name",
                "phone_number": "",
            },
            format="json",
            **self.auth,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.user.refresh_from_db()
        self.assertEqual(self.user.full_name, "Canonical Name")
        self.assertEqual(self.user.phone_number, "")
        self.assertEqual(response.data["phone"], "")

    def test_patch_profile_allows_keeping_own_email(self):
        response = self.client.patch(
            PROFILE_URL, {"email": "alex@example.com"}, format="json", **self.auth
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)

    def test_patch_profile_rejects_email_used_by_another_account(self):
        self.create_user(email="other@example.com")

        response = self.client.patch(
            PROFILE_URL, {"email": "OTHER@example.com"}, format="json", **self.auth
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "alex@example.com")

    def test_patch_profile_rejects_blank_name_and_invalid_phone(self):
        blank = self.client.patch(
            PROFILE_URL, {"full_name": "   "}, format="json", **self.auth
        )
        self.assertEqual(blank.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("full_name", blank.data)

        bad_phone = self.client.patch(
            PROFILE_URL, {"phone_number": "abc"}, format="json", **self.auth
        )
        self.assertEqual(bad_phone.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("phone_number", bad_phone.data)

    def test_profile_only_allows_get_and_patch(self):
        self.assertEqual(
            self.client.put(PROFILE_URL, {"full_name": "X"}, format="json", **self.auth).status_code,
            405,
        )
        self.assertEqual(
            self.client.delete(PROFILE_URL, **self.auth).status_code, 405
        )

    def test_upload_replace_and_remove_profile_picture(self):
        with tempfile.TemporaryDirectory() as media_root:
            with self.settings(MEDIA_ROOT=media_root):
                upload = self.client.patch(
                    PROFILE_URL,
                    {"profile_picture": make_image_file("avatar.png")},
                    format="multipart",
                    **self.auth,
                )
                self.assertEqual(upload.status_code, status.HTTP_200_OK, upload.data)
                self.assertTrue(upload.data["avatarUrl"].startswith("http://testserver/media/"))
                self.assertEqual(upload.data["avatarUrl"], upload.data["avatar_url"])
                self.assertIn("profile_picture", upload.data)

                self.user.refresh_from_db()
                first_name = self.user.profile_picture.name
                self.assertTrue(first_name.startswith("profile_pictures/"))
                storage = self.user.profile_picture.storage
                self.assertTrue(storage.exists(first_name))

                # Replacing the picture removes the previous file.
                replace = self.client.patch(
                    PROFILE_URL,
                    {"profile_picture": make_image_file("avatar2.png")},
                    format="multipart",
                    **self.auth,
                )
                self.assertEqual(replace.status_code, status.HTTP_200_OK, replace.data)
                self.user.refresh_from_db()
                second_name = self.user.profile_picture.name
                self.assertNotEqual(first_name, second_name)
                self.assertFalse(storage.exists(first_name))
                self.assertTrue(storage.exists(second_name))

                # Removing clears the field and deletes the file.
                remove = self.client.patch(
                    PROFILE_URL,
                    {"remove_profile_picture": True},
                    format="json",
                    **self.auth,
                )
                self.assertEqual(remove.status_code, status.HTTP_200_OK, remove.data)
                self.assertIsNone(remove.data["profile_picture"])
                self.assertIsNone(remove.data["avatarUrl"])
                self.user.refresh_from_db()
                self.assertFalse(self.user.profile_picture)
                self.assertFalse(storage.exists(second_name))

    def test_upload_rejects_invalid_image_type_and_mismatched_remove(self):
        with tempfile.TemporaryDirectory() as media_root:
            with self.settings(MEDIA_ROOT=media_root):
                bad_file = self.client.patch(
                    PROFILE_URL,
                    {"profile_picture": SimpleUploadedFile("notes.txt", b"not an image", content_type="text/plain")},
                    format="multipart",
                    **self.auth,
                )
                self.assertEqual(bad_file.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("profile_picture", bad_file.data)

                # Pillow-valid BMP is detected as image/bmp, which is not allowed.
                wrong_type = self.client.patch(
                    PROFILE_URL,
                    {"profile_picture": make_raw_image_file("avatar.bmp", "BMP", "image/bmp")},
                    format="multipart",
                    **self.auth,
                )
                self.assertEqual(wrong_type.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("profile_picture", wrong_type.data)

                oversized = self.client.patch(
                    PROFILE_URL,
                    {
                        "profile_picture": make_raw_image_file(
                            "avatar.png", "PNG", "image/png", padding_bytes=5 * 1024 * 1024
                        )
                    },
                    format="multipart",
                    **self.auth,
                )
                self.assertEqual(oversized.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("profile_picture", oversized.data)

                both = self.client.patch(
                    PROFILE_URL,
                    {
                        "profile_picture": make_image_file("avatar.png"),
                        "remove_profile_picture": True,
                    },
                    format="multipart",
                    **self.auth,
                )
                self.assertEqual(both.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("remove_profile_picture", both.data)


# ---------------------------------------------------------------------------
# Change password
# ---------------------------------------------------------------------------


class ChangePasswordTests(AccountAPITestCase):
    def setUp(self):
        self.user = self.create_user()
        login_response = self.login()
        self.access = login_response.data["access"]
        self.auth = self.bearer(self.access)
        self.old_refresh, self.old_csrf = self.tokens_from_cookies(login_response)

    def change(self, payload):
        return self.client.post(CHANGE_PASSWORD_URL, payload, format="json", **self.auth)

    def test_change_password_requires_authentication(self):
        response = self.client.post(
            CHANGE_PASSWORD_URL,
            {"current_password": PASSWORD, "new_password": NEW_PASSWORD},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_change_password_rejects_wrong_current_password(self):
        response = self.change(
            {"current_password": "WrongPassword1!", "new_password": NEW_PASSWORD}
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("current_password", response.data)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(PASSWORD))

    def test_change_password_rejects_weak_unchanged_or_mismatched_new_password(self):
        weak = self.change({"current_password": PASSWORD, "new_password": "12345678"})
        self.assertEqual(weak.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("new_password", weak.data)

        unchanged = self.change({"current_password": PASSWORD, "new_password": PASSWORD})
        self.assertEqual(unchanged.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("new_password", unchanged.data)

        mismatch = self.change(
            {
                "current_password": PASSWORD,
                "new_password": NEW_PASSWORD,
                "new_password_confirm": "DifferentPass1!",
            }
        )
        self.assertEqual(mismatch.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("new_password_confirm", mismatch.data)

    def test_change_password_success_revokes_tokens_and_clears_cookies(self):
        response = self.change(
            {
                "current_password": PASSWORD,
                "new_password": NEW_PASSWORD,
                "new_password_confirm": NEW_PASSWORD,
            }
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW_PASSWORD))
        self.assertFalse(self.user.check_password(PASSWORD))

        # Auth cookies are cleared in the response.
        self.assertEqual(response.cookies[settings.JWT_REFRESH_COOKIE_NAME].value, "")
        self.assertEqual(response.cookies[settings.JWT_CSRF_COOKIE_NAME].value, "")

        # Old password no longer works; new one does.
        self.assertEqual(self.login(password=PASSWORD).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.login(password=NEW_PASSWORD).status_code, status.HTTP_200_OK)

        # Previously issued refresh tokens are blacklisted.
        other_client = APIClient()
        other_client.cookies[settings.JWT_REFRESH_COOKIE_NAME] = self.old_refresh
        other_client.cookies[settings.JWT_CSRF_COOKIE_NAME] = self.old_csrf
        refresh_response = other_client.post(
            REFRESH_URL, {}, format="json", HTTP_X_CSRF_TOKEN=self.old_csrf
        )
        self.assertEqual(refresh_response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_change_password_accepts_camel_case_fields(self):
        response = self.change(
            {"currentPassword": PASSWORD, "newPassword": NEW_PASSWORD}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW_PASSWORD))

    def test_change_password_requires_fields(self):
        response = self.change({})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("current_password", response.data)
        self.assertIn("new_password", response.data)


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------


class SettingsTests(AccountAPITestCase):
    def setUp(self):
        self.user = self.create_user()
        self.access = self.login_and_get_access()
        self.auth = self.bearer(self.access)

    def test_settings_require_authentication(self):
        self.assertEqual(self.client.get(SETTINGS_URL).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(
            self.client.patch(SETTINGS_URL, {"currency": "EUR"}, format="json").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_get_settings_returns_defaults(self):
        response = self.client.get(SETTINGS_URL, **self.auth)

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        data = response.data
        self.assertEqual(data["currency"], "USD")
        self.assertTrue(data["email_notifications"])
        self.assertTrue(data["push_notifications"])
        self.assertTrue(data["settlement_reminders"])
        self.assertEqual(data["language"], "en")
        self.assertEqual(data["timezone"], "UTC")
        # camelCase mirrors for the frontend UserSettings type.
        self.assertTrue(data["emailNotifications"])
        self.assertTrue(data["pushNotifications"])
        self.assertIn("updated_at", data)

    def test_patch_settings_updates_preferences(self):
        response = self.client.patch(
            SETTINGS_URL,
            {
                "currency": "eur",
                "email_notifications": False,
                "push_notifications": False,
                "settlement_reminders": False,
                "language": "fr",
                "timezone": "Africa/Nairobi",
            },
            format="json",
            **self.auth,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["currency"], "EUR")
        self.assertFalse(response.data["email_notifications"])
        self.assertFalse(response.data["emailNotifications"])
        self.assertFalse(response.data["push_notifications"])
        self.assertFalse(response.data["pushNotifications"])
        self.assertFalse(response.data["settlement_reminders"])
        self.assertEqual(response.data["language"], "fr")
        self.assertEqual(response.data["timezone"], "Africa/Nairobi")

        self.user.settings.refresh_from_db()
        self.assertEqual(self.user.settings.currency, "EUR")
        self.assertFalse(self.user.settings.email_notifications)
        self.assertFalse(self.user.settings.push_notifications)
        self.assertEqual(self.user.settings.timezone, "Africa/Nairobi")

    def test_patch_settings_accepts_camel_case_aliases(self):
        response = self.client.patch(
            SETTINGS_URL,
            {
                "currency": "GBP",
                "emailNotifications": False,
                "pushNotifications": False,
            },
            format="json",
            **self.auth,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.user.settings.refresh_from_db()
        self.assertEqual(self.user.settings.currency, "GBP")
        self.assertFalse(self.user.settings.email_notifications)
        self.assertFalse(self.user.settings.push_notifications)

    def test_patch_settings_validates_values(self):
        cases = [
            ({"currency": "XYZ"}, "currency"),
            ({"language": "tlh"}, "language"),
            ({"timezone": "Mars/Olympus_Mons"}, "timezone"),
            ({"push_notifications": "maybe"}, "push_notifications"),
            ({"email_notifications": "maybe"}, "email_notifications"),
        ]
        for payload, error_field in cases:
            with self.subTest(payload=payload):
                response = self.client.patch(SETTINGS_URL, payload, format="json", **self.auth)
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn(error_field, response.data)
        self.user.settings.refresh_from_db()
        self.assertEqual(self.user.settings.currency, "USD")
        self.assertEqual(self.user.settings.timezone, "UTC")

    def test_settings_are_scoped_to_the_authenticated_user(self):
        other = self.create_user(email="other@example.com", full_name="Other User")
        # PATCHing settings must never accept a user id / affect other accounts.
        response = self.client.patch(
            SETTINGS_URL,
            {"currency": "INR", "user": other.id},
            format="json",
            **self.auth,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.user.settings.refresh_from_db()
        other.settings.refresh_from_db()
        self.assertEqual(self.user.settings.currency, "INR")
        self.assertEqual(other.settings.currency, "USD")


# ---------------------------------------------------------------------------
# Token refresh
# ---------------------------------------------------------------------------


class TokenRefreshTests(AccountAPITestCase):
    def setUp(self):
        self.user = self.create_user()

    def test_refresh_without_any_token_returns_401(self):
        response = self.client.post(REFRESH_URL, {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertIn("detail", response.data)

    def test_cookie_refresh_requires_matching_csrf_header(self):
        login_response = self.login()
        refresh, csrf = self.tokens_from_cookies(login_response)

        missing = self.client.post(REFRESH_URL, {}, format="json")
        self.assertEqual(missing.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("CSRF", missing.data["detail"])

        wrong = self.client.post(REFRESH_URL, {}, format="json", HTTP_X_CSRF_TOKEN="wrong-token")
        self.assertEqual(wrong.status_code, status.HTTP_403_FORBIDDEN)

        # A request with the refresh cookie but no CSRF cookie is rejected too.
        client = APIClient()
        client.cookies[settings.JWT_REFRESH_COOKIE_NAME] = refresh
        no_cookie = client.post(REFRESH_URL, {}, format="json", HTTP_X_CSRF_TOKEN=csrf)
        self.assertEqual(no_cookie.status_code, status.HTTP_403_FORBIDDEN)

    def test_cookie_refresh_rotates_tokens_and_blacklists_the_old_one(self):
        login_response = self.login()
        old_refresh, old_csrf = self.tokens_from_cookies(login_response)

        response = self.client.post(REFRESH_URL, {}, format="json", HTTP_X_CSRF_TOKEN=old_csrf)
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertIn("access", response.data)
        # Browser flow never exposes the refresh token in the JSON body.
        self.assertNotIn("refresh", response.data)

        new_refresh, new_csrf = self.tokens_from_cookies(response)
        self.assertNotEqual(new_refresh, old_refresh)
        self.assertNotEqual(new_csrf, old_csrf)

        # The new access token is accepted.
        profile = self.client.get(PROFILE_URL, **self.bearer(response.data["access"]))
        self.assertEqual(profile.status_code, status.HTTP_200_OK)

        # The rotated refresh token can refresh again with the new CSRF token.
        rotated = self.client.post(REFRESH_URL, {}, format="json", HTTP_X_CSRF_TOKEN=new_csrf)
        self.assertEqual(rotated.status_code, status.HTTP_200_OK, rotated.data)

        # The old refresh token is blacklisted.
        stale_client = APIClient()
        stale_client.cookies[settings.JWT_REFRESH_COOKIE_NAME] = old_refresh
        stale_client.cookies[settings.JWT_CSRF_COOKIE_NAME] = old_csrf
        reused = stale_client.post(REFRESH_URL, {}, format="json", HTTP_X_CSRF_TOKEN=old_csrf)
        self.assertEqual(reused.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_body_refresh_flow_returns_new_refresh_token_without_csrf(self):
        login_response = self.login(HTTP_X_TOKEN_DELIVERY="body")
        old_refresh = login_response.data["refresh"]

        client = APIClient()
        response = client.post(REFRESH_URL, {"refresh": old_refresh}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertNotEqual(response.data["refresh"], old_refresh)
        self.assertNotIn(settings.JWT_REFRESH_COOKIE_NAME, response.cookies)

        # Old token was blacklisted during rotation.
        reused = client.post(REFRESH_URL, {"refresh": old_refresh}, format="json")
        self.assertEqual(reused.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_refresh_rejects_invalid_or_wrong_type_tokens(self):
        invalid = APIClient().post(REFRESH_URL, {"refresh": "not-a-real-token"}, format="json")
        self.assertEqual(invalid.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertIn("detail", invalid.data)

        access = self.login().data["access"]
        wrong_type = APIClient().post(REFRESH_URL, {"refresh": access}, format="json")
        self.assertEqual(wrong_type.status_code, status.HTTP_401_UNAUTHORIZED)


# ---------------------------------------------------------------------------
# Logout
# ---------------------------------------------------------------------------


class LogoutTests(AccountAPITestCase):
    def setUp(self):
        self.user = self.create_user()

    def test_cookie_logout_requires_csrf_and_keeps_session_on_failure(self):
        login_response = self.login()
        _refresh, csrf = self.tokens_from_cookies(login_response)

        missing = self.client.post(LOGOUT_URL, {}, format="json")
        self.assertEqual(missing.status_code, status.HTTP_403_FORBIDDEN)

        wrong = self.client.post(LOGOUT_URL, {}, format="json", HTTP_X_CSRF_TOKEN="wrong")
        self.assertEqual(wrong.status_code, status.HTTP_403_FORBIDDEN)

        # Session was not revoked by the failed attempts.
        still_valid = self.client.post(REFRESH_URL, {}, format="json", HTTP_X_CSRF_TOKEN=csrf)
        self.assertEqual(still_valid.status_code, status.HTTP_200_OK)

    def test_cookie_logout_blacklists_refresh_token_and_clears_cookies(self):
        login_response = self.login()
        refresh, csrf = self.tokens_from_cookies(login_response)

        response = self.client.post(LOGOUT_URL, {}, format="json", HTTP_X_CSRF_TOKEN=csrf)
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["detail"], "Successfully logged out.")
        self.assertEqual(response.cookies[settings.JWT_REFRESH_COOKIE_NAME].value, "")
        self.assertEqual(response.cookies[settings.JWT_CSRF_COOKIE_NAME].value, "")

        stale_client = APIClient()
        stale_client.cookies[settings.JWT_REFRESH_COOKIE_NAME] = refresh
        stale_client.cookies[settings.JWT_CSRF_COOKIE_NAME] = csrf
        refreshed = stale_client.post(REFRESH_URL, {}, format="json", HTTP_X_CSRF_TOKEN=csrf)
        self.assertEqual(refreshed.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_with_body_refresh_token_needs_no_csrf(self):
        login_response = self.login(HTTP_X_TOKEN_DELIVERY="body")
        refresh = login_response.data["refresh"]

        client = APIClient()
        response = client.post(LOGOUT_URL, {"refresh": refresh}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)

        reused = client.post(REFRESH_URL, {"refresh": refresh}, format="json")
        self.assertEqual(reused.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_is_idempotent_and_ignores_invalid_tokens(self):
        no_session = self.client.post(LOGOUT_URL, {}, format="json")
        self.assertEqual(no_session.status_code, status.HTTP_200_OK)

        with_garbage = APIClient().post(
            LOGOUT_URL, {"refresh": "garbage-token"}, format="json"
        )
        self.assertEqual(with_garbage.status_code, status.HTTP_200_OK)

    def test_logout_ignores_stale_bearer_token(self):
        login_response = self.login(HTTP_X_TOKEN_DELIVERY="body")
        refresh = login_response.data["refresh"]

        response = APIClient().post(
            LOGOUT_URL,
            {"refresh": refresh},
            format="json",
            HTTP_AUTHORIZATION="Bearer stale.invalid.token",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)


# ---------------------------------------------------------------------------
# CORS and URL surface
# ---------------------------------------------------------------------------


class CorsAndRoutingTests(AccountAPITestCase):
    def test_cors_preflight_allows_frontend_origin_with_credentials(self):
        response = self.client.options(
            LOGIN_URL,
            HTTP_ORIGIN="http://localhost:3000",
            HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
            HTTP_ACCESS_CONTROL_REQUEST_HEADERS="content-type, x-csrf-token",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response["Access-Control-Allow-Origin"], "http://localhost:3000")
        self.assertEqual(response["Access-Control-Allow-Credentials"], "true")

    def test_cors_preflight_rejects_unknown_origin(self):
        response = self.client.options(
            LOGIN_URL,
            HTTP_ORIGIN="https://evil.example",
            HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
        )
        self.assertNotIn("Access-Control-Allow-Origin", response)

    def test_viewset_generic_routes_are_not_exposed(self):
        # Only the explicit auth routes exist; no /api/auth/ list/create/detail.
        self.assertEqual(self.client.get("/api/auth/").status_code, 404)
        self.assertEqual(self.client.get("/api/auth/1/").status_code, 404)

    def test_expected_url_names_resolve(self):
        from django.urls import reverse

        self.assertEqual(reverse("accounts:register"), REGISTER_URL)
        self.assertEqual(reverse("accounts:login"), LOGIN_URL)
        self.assertEqual(reverse("accounts:logout"), LOGOUT_URL)
        self.assertEqual(reverse("accounts:token-refresh"), REFRESH_URL)
        self.assertEqual(reverse("accounts:profile"), PROFILE_URL)
        self.assertEqual(reverse("accounts:change-password"), CHANGE_PASSWORD_URL)
        self.assertEqual(reverse("accounts:settings"), SETTINGS_URL)


# ---------------------------------------------------------------------------
# Models / manager
# ---------------------------------------------------------------------------


class CsrfTokenInBodyTests(AccountAPITestCase):
    """The CSRF token is also returned in the JSON body for cross-origin clients."""

    def test_login_register_and_refresh_return_matching_csrf_token(self):
        register = self.register()
        self.assertEqual(register.status_code, status.HTTP_201_CREATED)
        _, csrf = self.tokens_from_cookies(register)
        self.assertEqual(register.data["csrf_token"], csrf)

        login = self.login()
        refresh_cookie, csrf = self.tokens_from_cookies(login)
        self.assertEqual(login.data["csrf_token"], csrf)

        refreshed = self.client.post(
            REFRESH_URL, {}, format="json", HTTP_X_CSRF_TOKEN=login.data["csrf_token"]
        )
        self.assertEqual(refreshed.status_code, status.HTTP_200_OK, refreshed.data)
        _, new_csrf = self.tokens_from_cookies(refreshed)
        self.assertEqual(refreshed.data["csrf_token"], new_csrf)


class DeleteAccountTests(AccountAPITestCase):
    def setUp(self):
        self.user = self.create_user()
        self.access = self.login_and_get_access()
        self.headers = self.bearer(self.access)

    def _group_with(self, *members):
        from apps.groups.models import Group, GroupMember

        group = Group.objects.create(name="Trip", created_by=self.user)
        GroupMember.objects.create(group=group, user=self.user, role="admin")
        for member in members:
            GroupMember.objects.create(group=group, user=member, role="member")
        return group

    def test_requires_authentication_and_correct_password(self):
        self.assertEqual(
            self.client.post(DELETE_ACCOUNT_URL, {"password": PASSWORD}, format="json").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        wrong = self.client.post(
            DELETE_ACCOUNT_URL, {"password": "nope"}, format="json", **self.headers
        )
        self.assertEqual(wrong.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password", wrong.data)
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)

    def test_account_is_anonymised_and_cannot_log_in_again(self):
        response = self.client.post(
            DELETE_ACCOUNT_URL, {"password": PASSWORD}, format="json", **self.headers
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)
        self.assertNotEqual(self.user.email, "alex@example.com")
        self.assertEqual(self.user.full_name, "Deleted user")
        self.assertFalse(self.user.has_usable_password())
        self.assertEqual(self.login().status_code, status.HTTP_401_UNAUTHORIZED)

    def test_blocked_while_balance_is_outstanding(self):
        from apps.expenses.services import create_expense

        other = self.create_user(email="bo@example.com", full_name="Bo")
        group = self._group_with(other)
        create_expense(
            user=other,
            data={
                "group": group,
                "title": "Dinner",
                "amount": "100.00",
                "paid_by": other,
                "split_type": "equal",
                "splits": [{"user_id": self.user.id}, {"user_id": other.id}],
            },
        )
        response = self.client.post(
            DELETE_ACCOUNT_URL, {"password": PASSWORD}, format="json", **self.headers
        )
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)

    def test_admin_role_is_handed_over_and_solo_groups_are_deleted(self):
        from apps.groups.models import Group, GroupMember

        other = self.create_user(email="bo@example.com", full_name="Bo")
        shared = self._group_with(other)
        solo = self._group_with()
        response = self.client.post(
            DELETE_ACCOUNT_URL, {"password": PASSWORD}, format="json", **self.headers
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(
            GroupMember.objects.get(group=shared, user=other).role, "admin"
        )
        self.assertFalse(
            GroupMember.objects.get(group=shared, user=self.user).is_active
        )
        self.assertFalse(Group.objects.filter(pk=solo.pk).exists())


class UserModelTests(TestCase):
    def test_create_user_normalizes_email_hashes_password_and_creates_settings(self):
        user = User.objects.create_user(
            email="  Mixed@Case.COM ",
            password=PASSWORD,
            full_name="  Mixed Case  ",
        )

        self.assertEqual(user.email, "mixed@case.com")
        self.assertEqual(user.full_name, "Mixed Case")
        self.assertEqual(user.username, "mixed")
        self.assertTrue(user.is_active)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.check_password(PASSWORD))
        self.assertNotEqual(user.password, PASSWORD)
        self.assertEqual(user.get_full_name(), "Mixed Case")
        self.assertEqual(user.get_short_name(), "Mixed")
        self.assertEqual(str(user), "Mixed Case")
        self.assertTrue(UserSettings.objects.filter(user=user).exists())
        self.assertEqual(user.settings.currency, "USD")

    def test_create_user_requires_email(self):
        with self.assertRaises(ValueError):
            User.objects.create_user(email="", password=PASSWORD)

    def test_unique_usernames_are_generated_for_repeated_local_part(self):
        first = User.objects.create_user(email="sam@one.example", password=PASSWORD)
        second = User.objects.create_user(email="sam@two.example", password=PASSWORD)

        self.assertEqual(first.username, "sam")
        self.assertNotEqual(second.username, first.username)
        self.assertTrue(second.username.startswith("sam-"))

    def test_username_generation_handles_unusual_local_parts(self):
        user = User.objects.create_user(email="+++@example.com", password=PASSWORD)
        self.assertTrue(user.username)
        self.assertGreaterEqual(len(user.username), 1)

    def test_email_uniqueness_is_case_insensitive_at_database_level(self):
        User.objects.create_user(email="case@example.com", password=PASSWORD)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.create_user(email="CASE@example.com", password=PASSWORD)

    def test_create_superuser_sets_flags_and_settings(self):
        admin = User.objects.create_superuser(email="admin@example.com", password=PASSWORD)

        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)
        self.assertTrue(admin.is_active)
        self.assertTrue(admin.check_password(PASSWORD))
        self.assertTrue(UserSettings.objects.filter(user=admin).exists())
        self.assertEqual(str(admin), "admin@example.com")

    def test_create_superuser_validates_flags(self):
        with self.assertRaises(ValueError):
            User.objects.create_superuser(
                email="admin@example.com", password=PASSWORD, is_staff=False
            )
        with self.assertRaises(ValueError):
            User.objects.create_superuser(email="admin@example.com", password=None)

    def test_settings_defaults_and_str(self):
        user = User.objects.create_user(email="defaults@example.com", password=PASSWORD)
        user_settings = user.settings

        self.assertEqual(user_settings.currency, "USD")
        self.assertTrue(user_settings.email_notifications)
        self.assertTrue(user_settings.push_notifications)
        self.assertTrue(user_settings.settlement_reminders)
        self.assertEqual(user_settings.language, "en")
        self.assertEqual(user_settings.timezone, "UTC")
        self.assertEqual(str(user_settings), "Settings for defaults@example.com")
