"""
Django settings for the SplitX backend.

All environment-specific values are read from ``backend/.env`` (loaded with
python-dotenv) or from real environment variables, which take precedence.

Key sections:
  * Core security / hosts
  * Installed apps (all ``apps/*`` packages are registered; only accounts has
    models so far, later tasks fill groups, invitations, expenses, receipts and
    settlements)
  * PostgreSQL database configuration (SQLite is available through env vars
    for running tests without a local PostgreSQL server)
  * Django REST Framework + SimpleJWT
  * HttpOnly refresh-cookie / double-submit CSRF settings
  * CORS for the Next.js frontend
  * Static and media files
"""

from datetime import timedelta
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv
import dj_database_url
# ---------------------------------------------------------------------------
# Paths and environment helpers
# ---------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def env(name: str, default=None):
    """Read a string env var, treating empty values as unset."""
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        return default
    return value.strip()


def env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def env_int(name: str, default: int) -> int:
    raw = env(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ImproperlyConfigured(f"{name} must be an integer, got {raw!r}.") from exc


def env_list(name: str, default: str = "") -> list[str]:
    raw = env(name)
    if raw is None:
        raw = default
    return [item.strip() for item in raw.split(",") if item.strip()]


# ---------------------------------------------------------------------------
# Core security
# ---------------------------------------------------------------------------

SECRET_KEY = env("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    raise ImproperlyConfigured(
        "DJANGO_SECRET_KEY is not set. Copy backend/.env.example to backend/.env "
        "and set a strong secret key."
    )

DEBUG = env_bool("DJANGO_DEBUG", False)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,[::1]")

# ---------------------------------------------------------------------------
# Applications
# ---------------------------------------------------------------------------

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third-party
    "corsheaders",
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    # Local apps (backend/apps/*)
    "apps.accounts.apps.AccountsConfig",
    "apps.groups.apps.GroupsConfig",
    "apps.invitations.apps.InvitationsConfig",
    "apps.expenses.apps.ExpensesConfig",
    "apps.receipts.apps.ReceiptsConfig",
    "apps.settlements.apps.SettlementsConfig",
    "apps.dashboard.apps.DashboardConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # CorsMiddleware must run before CommonMiddleware and as early as possible.
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

if not DEBUG:
    # WhiteNoise serves collected static files in production; runserver already
    # serves static files while DEBUG=True.
    MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "django.template.context_processors.request",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# ---------------------------------------------------------------------------
# Database (PostgreSQL by default; SQLite selectable for tests)
# ---------------------------------------------------------------------------

# _ENGINE_ALIASES = {
#     "postgres": "django.db.backends.postgresql",
#     "postgresql": "django.db.backends.postgresql",
#     "sqlite": "django.db.backends.sqlite3",
#     "sqlite3": "django.db.backends.sqlite3",
# }

DATABASES = {
    "default": dj_database_url.parse(
        os.getenv("DATABASE_URL"),
        conn_max_age=600,
        conn_health_checks=True,
    )
}

# def _build_database_config() -> dict:
#     raw_engine = env("DB_ENGINE", "postgresql")
#     engine = _ENGINE_ALIASES.get(raw_engine.lower(), raw_engine)

#     if engine == "django.db.backends.sqlite3":
#         name = env("DB_NAME", "db.sqlite3")
#         if name == ":memory:":
#             resolved_name = name
#         else:
#             path = Path(name)
#             resolved_name = path if path.is_absolute() else BASE_DIR / path
#         return {"ENGINE": engine, "NAME": resolved_name}

#     config = {
#         "ENGINE": engine,
#         "NAME": env("DB_NAME", "splitx"),
#         "USER": env("DB_USER", "postgres"),
#         "PASSWORD": env("DB_PASSWORD", ""),
#         "HOST": env("DB_HOST", "localhost"),
#         "PORT": env("DB_PORT", "5432"),
#         "CONN_MAX_AGE": env_int("DB_CONN_MAX_AGE", 60),
#     }
#     sslmode = env("DB_SSLMODE")
#     if sslmode:
#         config["OPTIONS"] = {"sslmode": sslmode}
#     return config


# DATABASES = {"default": _build_database_config()}

# ---------------------------------------------------------------------------
# Authentication and custom user model
# ---------------------------------------------------------------------------

# Must be set before the first migration of the accounts app.
AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

# ---------------------------------------------------------------------------
# Django REST Framework
# ---------------------------------------------------------------------------

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    # Secure by default: every new endpoint requires a valid access token unless
    # it explicitly overrides permissions (login/register/logout do).
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.IsAuthenticated",),
    "DEFAULT_PARSER_CLASSES": (
        "rest_framework.parsers.JSONParser",
        "rest_framework.parsers.MultiPartParser",
        "rest_framework.parsers.FormParser",
    ),
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "TEST_REQUEST_DEFAULT_FORMAT": "json",
}

if DEBUG:
    # Browsable API is convenient during local development only.
    REST_FRAMEWORK["DEFAULT_RENDERER_CLASSES"].append(
        "rest_framework.renderers.BrowsableAPIRenderer"
    )

# ---------------------------------------------------------------------------
# SimpleJWT: short-lived access tokens, rotating + blacklisted refresh tokens
# ---------------------------------------------------------------------------

JWT_ACCESS_TOKEN_MINUTES = env_int("JWT_ACCESS_TOKEN_MINUTES", 15)
JWT_REFRESH_TOKEN_DAYS = env_int("JWT_REFRESH_TOKEN_DAYS", 7)
if JWT_ACCESS_TOKEN_MINUTES <= 0 or JWT_REFRESH_TOKEN_DAYS <= 0:
    raise ImproperlyConfigured("JWT token lifetimes must be positive numbers.")

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=JWT_ACCESS_TOKEN_MINUTES),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=JWT_REFRESH_TOKEN_DAYS),
    # Every refresh issues a new refresh token and blacklists the old one, so
    # a stolen refresh token stops working after the legitimate user refreshes.
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": False,
    "ALGORITHM": env("JWT_ALGORITHM", "HS256"),
    "SIGNING_KEY": env("JWT_SIGNING_KEY", SECRET_KEY),
    "VERIFYING_KEY": env("JWT_VERIFYING_KEY"),
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}

# ---------------------------------------------------------------------------
# Refresh-token cookie + CSRF double-submit configuration
# ---------------------------------------------------------------------------

JWT_REFRESH_COOKIE_NAME = env("JWT_REFRESH_COOKIE_NAME", "splitx_refresh_token")
JWT_REFRESH_COOKIE_PATH = env("JWT_REFRESH_COOKIE_PATH", "/api/auth/")
JWT_REFRESH_COOKIE_SAMESITE = env("JWT_REFRESH_COOKIE_SAMESITE", "Lax")
if JWT_REFRESH_COOKIE_SAMESITE not in {"Lax", "Strict", "None"}:
    raise ImproperlyConfigured("JWT_REFRESH_COOKIE_SAMESITE must be Lax, Strict or None.")

JWT_CSRF_COOKIE_NAME = env("JWT_CSRF_COOKIE_NAME", "splitx_csrf_token")
JWT_CSRF_HEADER_NAME = "X-CSRF-Token"
# Secure cookies are required for HTTPS; default to True outside DEBUG.
JWT_COOKIE_SECURE = env_bool("JWT_COOKIE_SECURE", default=not DEBUG)

# ---------------------------------------------------------------------------
# CORS / CSRF trusted origins (Next.js frontend)
# ---------------------------------------------------------------------------

CORS_ALLOWED_ORIGINS = env_list(
    "CORS_ALLOWED_ORIGINS",
    "http://localhost:3000,http://127.0.0.1:3000",
)
# Required for the browser to send the HttpOnly refresh cookie cross-origin.
# Never combine CORS_ALLOW_CREDENTIALS with CORS_ALLOW_ALL_ORIGINS.
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_HEADERS = [
    "accept",
    "accept-encoding",
    "authorization",
    "content-type",
    "dnt",
    "origin",
    "user-agent",
    "x-csrftoken",
    "x-csrf-token",
    "x-requested-with",
    "x-token-delivery",
]
CSRF_TRUSTED_ORIGINS = env_list(
    "CSRF_TRUSTED_ORIGINS", ",".join(CORS_ALLOWED_ORIGINS)
)

# ---------------------------------------------------------------------------
# Groups and invitations
# ---------------------------------------------------------------------------

# Public base URL of the Next.js frontend. Invitation links (and the data encoded
# in QR codes) point to FRONTEND_BASE_URL + INVITE_LINK_PATH + <token>.
FRONTEND_BASE_URL = env("FRONTEND_BASE_URL", "http://localhost:3000").rstrip("/")
INVITE_LINK_PATH = env("INVITE_LINK_PATH", "/invite/")
# Lifetime (in hours) of newly created group invitations; default 7 days.
INVITATION_EXPIRY_HOURS = env_int("INVITATION_EXPIRY_HOURS", 168)
# Send manual invitations by email when True. Off by default so local setups do
# not need an SMTP server; the API always returns the invitation link.
INVITATION_EMAIL_ENABLED = env_bool("INVITATION_EMAIL_ENABLED", False)

# ---------------------------------------------------------------------------
# Expenses and receipts (Tesseract OCR)
# ---------------------------------------------------------------------------

# Maximum receipt image size in bytes (10 MB by default).
MAX_RECEIPT_IMAGE_SIZE = env_int("MAX_RECEIPT_IMAGE_SIZE", 10 * 1024 * 1024)
# Explicit path to the Tesseract executable. Needed on Windows when
# tesseract.exe is not on PATH, e.g. C:\Program Files\Tesseract-OCR\tesseract.exe
TESSERACT_CMD = env("TESSERACT_CMD", "")
# Installed Tesseract language pack(s), e.g. "eng" or "eng+deu".
RECEIPT_OCR_LANGUAGE = env("RECEIPT_OCR_LANGUAGE", "eng")
# Extra Tesseract configuration passed to pytesseract (--psm 6 suits receipts).
RECEIPT_OCR_CONFIG = env("RECEIPT_OCR_CONFIG", "--psm 6")
# Timeout in seconds for one Tesseract run (0 disables the timeout).
RECEIPT_OCR_TIMEOUT = env_int("RECEIPT_OCR_TIMEOUT", 30)
# Ambiguous numeric dates like 05/06/2026: True = DD/MM/YYYY, False = MM/DD/YYYY.
RECEIPT_DATE_DAYFIRST = env_bool("RECEIPT_DATE_DAYFIRST", True)

# ---------------------------------------------------------------------------
# Internationalization
# ---------------------------------------------------------------------------

LANGUAGE_CODE = "en-us"
TIME_ZONE = env("DJANGO_TIME_ZONE", "UTC")
USE_I18N = True
USE_TZ = True

# ---------------------------------------------------------------------------
# Static and media files
# ---------------------------------------------------------------------------

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": (
            "django.contrib.staticfiles.storage.StaticFilesStorage"
            if DEBUG
            else "whitenoise.storage.CompressedManifestStaticFilesStorage"
        )
    },
}

# Profile pictures are capped at 5 MB in the serializer; allow enough body room.
DATA_UPLOAD_MAX_MEMORY_SIZE = env_int("DATA_UPLOAD_MAX_MEMORY_SIZE", 5 * 1024 * 1024)
FILE_UPLOAD_MAX_MEMORY_SIZE = env_int("FILE_UPLOAD_MAX_MEMORY_SIZE", 5 * 1024 * 1024)

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# Production security hardening (active when DEBUG=False)
# ---------------------------------------------------------------------------

SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"

if not DEBUG:
    SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", True)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = env_int("DJANGO_SECURE_HSTS_SECONDS", 3600)
    SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool(
        "DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS", True
    )
    SECURE_HSTS_PRELOAD = env_bool("DJANGO_SECURE_HSTS_PRELOAD", False)

if env_bool("DJANGO_TRUST_X_FORWARDED_PROTO", False):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
