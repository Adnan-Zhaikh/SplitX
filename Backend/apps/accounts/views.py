"""
Account API views.

All account endpoints are actions on a single DRF ``ModelViewSet``
(``UserViewSet``) mapped explicitly in ``urls.py`` so only the intended routes
exist.  Token refresh uses a small ``TokenRefreshView`` subclass that reads the
HttpOnly refresh cookie (with CSRF verification) or a body token for native
clients.
"""

from django.conf import settings as django_settings
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from . import services
from .permissions import IsOwner, IsSelf
from .serializers import (
    ChangePasswordSerializer,
    DeleteAccountSerializer,
    LoginSerializer,
    LogoutSerializer,
    ProfileSerializer,
    ProfileUpdateSerializer,
    RegisterSerializer,
    UserSerializer,
    UserSettingsSerializer,
)

User = get_user_model()


def _wants_body_tokens(request) -> bool:
    """Native/CLI clients may request the refresh token in the JSON response
    by sending ``X-Token-Delivery: body`` on login/register."""
    return request.headers.get("X-Token-Delivery", "").strip().lower() == "body"


class UserViewSet(ModelViewSet):
    """ModelViewSet backing all ``/api/auth/*`` account endpoints.

    Routed actions:
      - ``register``        POST   public
      - ``login``           POST   public
      - ``logout``          POST   public (refresh cookie + CSRF or body token)
      - ``profile``         GET/PATCH  authenticated, self only
      - ``change_password`` POST   authenticated
      - ``user_settings``   GET/PATCH  authenticated, owner only
        (mapped to ``/api/auth/settings/``; the method is not named ``settings``
        because ``APIView.settings`` is DRF's api_settings attribute)
    """

    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]

    PUBLIC_ACTIONS = {"register", "login", "logout"}

    def get_queryset(self):
        """Never expose other users through this viewset."""
        user = self.request.user
        if not user or not user.is_authenticated:
            return User.objects.none()
        return User.objects.filter(pk=user.pk)

    def initialize_request(self, request, *args, **kwargs):
        # ViewSetMixin sets ``self.action`` only *after* APIView.initialize_request
        # has already built the authenticators, so resolve the action first.
        self.action = self.action_map.get(request.method.lower())
        return super().initialize_request(request, *args, **kwargs)

    def get_authenticators(self):
        # Public auth actions must not fail because a stale/invalid Bearer token
        # was sent (e.g. logging in while an expired token is still stored).
        # Unmapped methods (-> 405) also skip authentication so they return 405
        # instead of a misleading 401.
        action = getattr(self, "action", None)
        if action in self.PUBLIC_ACTIONS or action is None:
            return []
        return super().get_authenticators()

    def get_permissions(self):
        # ``action is None`` means the HTTP method is not mapped to any viewset
        # action for this URL (e.g. GET on /auth/login/).  Leave permissions
        # empty so Django returns 405 Method Not Allowed instead of 403.
        if self.action is None:
            return []
        if self.action in self.PUBLIC_ACTIONS:
            return [AllowAny()]
        if self.action == "profile":
            return [IsAuthenticated(), IsSelf()]
        if self.action == "user_settings":
            return [IsAuthenticated(), IsOwner()]
        return [IsAuthenticated()]

    def get_serializer_class(self):
        mapping = {
            "register": RegisterSerializer,
            "login": LoginSerializer,
            "logout": LogoutSerializer,
            "profile": ProfileSerializer,
            "change_password": ChangePasswordSerializer,
            "delete_account": DeleteAccountSerializer,
            "user_settings": UserSettingsSerializer,
        }
        return mapping.get(self.action, self.serializer_class)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _auth_response(self, request, user, refresh, access, *, status_code):
        """Build the login/register response and attach the auth cookies."""
        payload = {
            "access": access,
            "token_type": "Bearer",
            "expires_in": services.access_token_expires_in(),
            "user": UserSerializer(user, context={"request": request}).data,
        }
        if _wants_body_tokens(request):
            # Non-browser clients cannot use cookies, so return the refresh token.
            payload["refresh"] = str(refresh)

        response = Response(payload, status=status_code)
        payload["csrf_token"] = services.set_auth_cookies(response, str(refresh))
        return response

    # ------------------------------------------------------------------
    # Auth actions (public)
    # ------------------------------------------------------------------

    def register(self, request):
        """POST /api/auth/register/ -> 201 with user + tokens, or 400 field errors."""
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        refresh, access = services.issue_tokens_for_user(user)
        return self._auth_response(
            request, user, refresh, access, status_code=status.HTTP_201_CREATED
        )

    def login(self, request):
        """POST /api/auth/login/ -> 200 with user + access token, or 401."""
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = services.authenticate_user(
            request,
            email=serializer.validated_data["email"],
            password=serializer.validated_data["password"],
        )
        services.touch_last_login(user)
        refresh, access = services.issue_tokens_for_user(user)
        return self._auth_response(
            request, user, refresh, access, status_code=status.HTTP_200_OK
        )

    def logout(self, request):
        """POST /api/auth/logout/ -> 200; blacklists the refresh token, clears cookies.

        The refresh token is read from the JSON body (no CSRF needed because it
        is not an ambient credential) or from the HttpOnly cookie (CSRF header
        required).  Logout is idempotent.
        """
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        body_token = serializer.validated_data.get("refresh") or None

        if body_token:
            services.blacklist_refresh_token(body_token)
        else:
            cookie_token = request.COOKIES.get(django_settings.JWT_REFRESH_COOKIE_NAME)
            if cookie_token:
                services.verify_csrf_header(request)
                services.blacklist_refresh_token(cookie_token)

        response = Response(
            {"detail": "Successfully logged out."}, status=status.HTTP_200_OK
        )
        services.clear_auth_cookies(response)
        return response

    # ------------------------------------------------------------------
    # Profile
    # ------------------------------------------------------------------

    def profile(self, request):
        """GET/PATCH /api/auth/profile/ for the authenticated user."""
        user = request.user
        self.check_object_permissions(request, user)

        if request.method == "GET":
            return Response(ProfileSerializer(user, context={"request": request}).data)

        serializer = ProfileUpdateSerializer(
            user,
            data=request.data,
            partial=True,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        user = services.update_profile(user, serializer.validated_data)
        return Response(ProfileSerializer(user, context={"request": request}).data)

    # ------------------------------------------------------------------
    # Password change
    # ------------------------------------------------------------------

    def change_password(self, request):
        """POST /api/auth/change-password/ -> 200; revokes sessions and clears cookies."""
        serializer = ChangePasswordSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        services.set_user_password(request.user, serializer.validated_data["new_password"])

        response = Response(
            {"detail": "Password changed successfully. Please sign in again."},
            status=status.HTTP_200_OK,
        )
        services.clear_auth_cookies(response)
        return response

    # ------------------------------------------------------------------
    # Account deletion
    # ------------------------------------------------------------------

    def delete_account(self, request):
        """POST /api/auth/delete-account/ -> 200; anonymises the account.

        Requires the current password.  Returns 409 while the user still has an
        unsettled balance in any group.
        """
        serializer = DeleteAccountSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        services.delete_account(request.user)

        response = Response(
            {"detail": "Your account has been deleted."}, status=status.HTTP_200_OK
        )
        services.clear_auth_cookies(response)
        return response

    # ------------------------------------------------------------------
    # Settings
    # ------------------------------------------------------------------

    def user_settings(self, request):
        """GET/PATCH /api/auth/settings/ for the authenticated user."""
        user_settings = services.get_user_settings(request.user)
        self.check_object_permissions(request, user_settings)

        if request.method == "GET":
            return Response(UserSettingsSerializer(user_settings).data)

        serializer = UserSettingsSerializer(
            user_settings, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class CookieTokenRefreshView(TokenRefreshView):
    """POST /api/auth/token/refresh/

    Two supported flows:

    * Browser (default): the refresh token is read from the HttpOnly
      ``splitx_refresh_token`` cookie.  The request must carry the
      ``X-CSRF-Token`` header matching the ``splitx_csrf_token`` cookie.
      The rotated refresh token is written back to the cookie only.
    * Native/CLI: send ``{"refresh": "<token>"}`` in the JSON body; no CSRF
      check is needed and the rotated refresh token is returned in the body too.
    """

    permission_classes = (AllowAny,)

    def post(self, request, *args, **kwargs):
        raw_body_token = request.data.get("refresh") if hasattr(request.data, "get") else None
        from_body = isinstance(raw_body_token, str) and raw_body_token.strip() != ""

        if from_body:
            refresh = raw_body_token.strip()
        else:
            refresh = request.COOKIES.get(django_settings.JWT_REFRESH_COOKIE_NAME)

        if not refresh:
            return Response(
                {"detail": "Refresh token was not provided."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if not from_body:
            services.verify_csrf_header(request)  # raises 403 on failure

        serializer = self.get_serializer(data={"refresh": refresh})
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError as exc:
            detail = exc.args[0] if exc.args else "Token is invalid or expired."
            return Response({"detail": str(detail)}, status=status.HTTP_401_UNAUTHORIZED)

        data = serializer.validated_data
        new_refresh = data.get("refresh")
        payload = {
            "access": str(data["access"]),
            "token_type": "Bearer",
            "expires_in": services.access_token_expires_in(),
        }
        if from_body and new_refresh:
            payload["refresh"] = str(new_refresh)

        response = Response(payload, status=status.HTTP_200_OK)
        if not from_body and new_refresh:
            # Rotation is enabled, so persist the new refresh + CSRF cookies.
            payload["csrf_token"] = services.set_auth_cookies(response, new_refresh)
        return response
