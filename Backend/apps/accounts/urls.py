"""
URL routes for the accounts app. Included under ``/api/`` by``config/urls.py``.

Endpoints (all trailing-slash):
    POST  /api/auth/register/
    POST  /api/auth/login/
    POST  /api/auth/logout/
    POST  /api/auth/token/refresh/
    GET   /api/auth/profile/
    PATCH /api/auth/profile/
    POST  /api/auth/change-password/
    POST  /api/auth/delete-account/
    GET   /api/auth/settings/
    PATCH /api/auth/settings/
"""

from django.urls import path

from .views import CookieTokenRefreshView, UserViewSet

app_name = "accounts"

urlpatterns = [
    path(
        "auth/register/",
        UserViewSet.as_view({"post": "register"}),
        name="register",
    ),
    path(
        "auth/login/",
        UserViewSet.as_view({"post": "login"}),
        name="login",
    ),
    path(
        "auth/logout/",
        UserViewSet.as_view({"post": "logout"}),
        name="logout",
    ),
    path(
        "auth/token/refresh/",
        CookieTokenRefreshView.as_view(),
        name="token-refresh",
    ),
    path(
        "auth/profile/",
        UserViewSet.as_view({"get": "profile", "patch": "profile"}),
        name="profile",
    ),
    path(
        "auth/change-password/",
        UserViewSet.as_view({"post": "change_password"}),
        name="change-password",
    ),
    path(
        "auth/delete-account/",
        UserViewSet.as_view({"post": "delete_account"}),
        name="delete-account",
    ),
    path(
        "auth/settings/",
        UserViewSet.as_view({"get": "user_settings", "patch": "user_settings"}),
        name="settings",
    ),
]
