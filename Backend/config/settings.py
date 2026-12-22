
"""
Django settings for SplitX.

Production deployment:
    Hosting: Render
    Frontend: https://split-x-six.vercel.app
    Database: PostgreSQL
    Authentication: JWT + HttpOnly refresh cookie
"""

from datetime import timedelta
import os
from pathlib import Path

import dj_database_url
from dotenv import load_dotenv
from django.core.exceptions import ImproperlyConfigured


# ============================================================
# PATHS AND ENVIRONMENT
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent

# Local .env is optional. Render environment variables take priority.
load_dotenv(BASE_DIR / ".env")


def env(name: str, default=None):
    value = os.environ.get(name)

    if value is None or value.strip() == "":
        return default

    return value.strip()


def env_bool(name: str, default=False):
    value = os.environ.get(name)

    if value is None or value.strip() == "":
        return default

    return value.strip().lower() in {
        "true", "1", "yes", "on"
    }


def env_int(name: str, default):
    value = env(name)

    if value is None:
        return default

    try:
        return int(value)
    except ValueError as exc:
        raise ImproperlyConfigured(
            f"{name} must be an integer."
        ) from exc


def env_list(name: str, default=""):
    value = env(name, default)

    return [
        item.strip()
        for item in value.split(",")
        if item.strip()
    ]


# ============================================================
# CORE SECURITY
# ============================================================

SECRET_KEY = env("DJANGO_SECRET_KEY")

if not SECRET_KEY:
    raise ImproperlyConfigured(
        "DJANGO_SECRET_KEY environment variable is required."
    )


DEBUG = env_bool("DJANGO_DEBUG", False)


# Allowed hosts
ALLOWED_HOSTS = env_list(
    "DJANGO_ALLOWED_HOSTS",
    "localhost,127.0.0.1,[::1]"
)

# Render production hostname
RENDER_HOSTNAME = env("RENDER_EXTERNAL_HOSTNAME")

if RENDER_HOSTNAME and RENDER_HOSTNAME not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(RENDER_HOSTNAME)

# Explicit fallback for SplitX deployment
if "splitx-w5yv.onrender.com" not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append("splitx-w5yv.onrender.com")


# ============================================================
# INSTALLED APPLICATIONS
# ============================================================

INSTALLED_APPS = [
    # Django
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

    # SplitX applications
    "apps.accounts.apps.AccountsConfig",
    "apps.groups.apps.GroupsConfig",
    "apps.invitations.apps.InvitationsConfig",
    "apps.expenses.apps.ExpensesConfig",
    "apps.receipts.apps.ReceiptsConfig",
    "apps.settlements.apps.SettlementsConfig",
    "apps.dashboard.apps.DashboardConfig",
]


# ============================================================
# MIDDLEWARE
# ============================================================

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",

    # Static file serving
    "whitenoise.middleware.WhiteNoiseMiddleware",

    # CORS
    "corsheaders.middleware.CorsMiddleware",

    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]


# ============================================================
# URL AND APPLICATION CONFIGURATION
# ============================================================

ROOT_URLCONF = "config.urls"

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"


TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]


# ============================================================
# DATABASE - POSTGRESQL
# ============================================================

DATABASE_URL = env("DATABASE_URL")

if not DATABASE_URL:
    raise ImproperlyConfigured(
        "DATABASE_URL environment variable is required."
    )


DATABASES = {
    "default": dj_database_url.parse(
        DATABASE_URL,
        conn_max_age=600,
        conn_health_checks=True,
    )
}


# ============================================================
# CUSTOM USER MODEL
# ============================================================

AUTH_USER_MODEL = "accounts.User"


# ============================================================
# PASSWORD SECURITY
# ============================================================

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "UserAttributeSimilarityValidator"
        ),
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "MinimumLengthValidator"
        ),
        "OPTIONS": {
            "min_length": 8
        },
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "CommonPasswordValidator"
        ),
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "NumericPasswordValidator"
        ),
    },
]


# ============================================================
# DJANGO REST FRAMEWORK
# ============================================================

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),

    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),

    "DEFAULT_PARSER_CLASSES": (
        "rest_framework.parsers.JSONParser",
        "rest_framework.parsers.MultiPartParser",
        "rest_framework.parsers.FormParser",
    ),

    "DEFAULT_RENDERER_CLASSES": (
        "rest_framework.renderers.JSONRenderer",
    ),

    "TEST_REQUEST_DEFAULT_FORMAT": "json",
}


if DEBUG:
    REST_FRAMEWORK["DEFAULT_RENDERER_CLASSES"] += (
        "rest_framework.renderers.BrowsableAPIRenderer",
    )


# ============================================================
# JWT AUTHENTICATION
# ============================================================

JWT_ACCESS_TOKEN_MINUTES = env_int(
    "JWT_ACCESS_TOKEN_MINUTES", 15
)

JWT_REFRESH_TOKEN_DAYS = env_int(
    "JWT_REFRESH_TOKEN_DAYS", 7
)

if JWT_ACCESS_TOKEN_MINUTES <= 0 or JWT_REFRESH_TOKEN_DAYS <= 0:
    raise ImproperlyConfigured(
        "JWT token lifetimes must be positive."
    )


SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(
        minutes=JWT_ACCESS_TOKEN_MINUTES
    ),

    "REFRESH_TOKEN_LIFETIME": timedelta(
        days=JWT_REFRESH_TOKEN_DAYS
    ),

    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": False,

    "ALGORITHM": env("JWT_ALGORITHM", "HS256"),

    "SIGNING_KEY": env(
        "JWT_SIGNING_KEY",
        SECRET_KEY
    ),

    "VERIFYING_KEY": env("JWT_VERIFYING_KEY", ""),

    "AUTH_HEADER_TYPES": ("Bearer",),

    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}


# ============================================================
# JWT REFRESH COOKIE AND CSRF
# ============================================================

JWT_REFRESH_COOKIE_NAME = env(
    "JWT_REFRESH_COOKIE_NAME",
    "splitx_refresh_token"
)

JWT_REFRESH_COOKIE_PATH = env(
    "JWT_REFRESH_COOKIE_PATH",
    "/api/auth/"
)

JWT_REFRESH_COOKIE_SAMESITE = env(
    "JWT_REFRESH_COOKIE_SAMESITE",
    "None" if not DEBUG else "Lax"
)

if JWT_REFRESH_COOKIE_SAMESITE not in {
    "Lax", "Strict", "None"
}:
    raise ImproperlyConfigured(
        "Invalid JWT_REFRESH_COOKIE_SAMESITE value."
    )


JWT_CSRF_COOKIE_NAME = env(
    "JWT_CSRF_COOKIE_NAME",
    "splitx_csrf_token"
)

JWT_CSRF_HEADER_NAME = "X-CSRF-Token"

JWT_COOKIE_SECURE = env_bool(
    "JWT_COOKIE_SECURE",
    default=not DEBUG
)


# ============================================================
# CORS CONFIGURATION
# ============================================================

# Origins that may call the API from a browser with credentials.  The Next.js
# app normally proxies ``/api`` to this server (see frontend/next.config.ts),
# in which case CORS is not involved at all; these entries only matter when the
# browser talks to this server directly.
CORS_ALLOWED_ORIGINS = env_list(
    "CORS_ALLOWED_ORIGINS",
    (
        "http://localhost:3000,"
        "http://127.0.0.1:3000,"
        "https://split-x-six.vercel.app"
    )
)

# Required for cross-origin refresh-cookie requests.
CORS_ALLOW_CREDENTIALS = True


from corsheaders.defaults import default_headers

CORS_ALLOW_HEADERS = [
    *default_headers,
    "x-csrf-token",
    "x-token-delivery",
]


# ============================================================
# CSRF CONFIGURATION
# ============================================================

CSRF_TRUSTED_ORIGINS = env_list(
    "CSRF_TRUSTED_ORIGINS",
    ",".join(CORS_ALLOWED_ORIGINS)
)

# Cross-site cookie configuration for Vercel frontend.
CSRF_COOKIE_SAMESITE = (
    "None" if not DEBUG else "Lax"
)

CSRF_COOKIE_SECURE = not DEBUG

SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = not DEBUG


# ============================================================
# SPLITX FRONTEND AND INVITATIONS
# ============================================================

FRONTEND_BASE_URL = env(
    "FRONTEND_BASE_URL",
    "http://localhost:3000" if DEBUG else "https://split-x-six.vercel.app"
).rstrip("/")

INVITE_LINK_PATH = env(
    "INVITE_LINK_PATH",
    "/invite/"
)

INVITATION_EXPIRY_HOURS = env_int(
    "INVITATION_EXPIRY_HOURS",
    168
)

INVITATION_EMAIL_ENABLED = env_bool(
    "INVITATION_EMAIL_ENABLED",
    False
)


# ============================================================
# RECEIPT OCR CONFIGURATION
# ============================================================

MAX_RECEIPT_IMAGE_SIZE = env_int(
    "MAX_RECEIPT_IMAGE_SIZE",
    10 * 1024 * 1024
)

TESSERACT_CMD = env(
    "TESSERACT_CMD",
    ""
)

RECEIPT_OCR_LANGUAGE = env(
    "RECEIPT_OCR_LANGUAGE",
    "eng"
)

RECEIPT_OCR_CONFIG = env(
    "RECEIPT_OCR_CONFIG",
    "--psm 6"
)

RECEIPT_OCR_TIMEOUT = env_int(
    "RECEIPT_OCR_TIMEOUT",
    30
)

RECEIPT_DATE_DAYFIRST = env_bool(
    "RECEIPT_DATE_DAYFIRST",
    True
)


# ============================================================
# INTERNATIONALIZATION
# ============================================================

LANGUAGE_CODE = "en-us"

TIME_ZONE = env(
    "DJANGO_TIME_ZONE",
    "UTC"
)

USE_I18N = True
USE_TZ = True


# ============================================================
# STATIC FILES
# ============================================================

STATIC_URL = "/static/"

STATIC_ROOT = BASE_DIR / "staticfiles"

STORAGES = {
    "default": {
        "BACKEND": (
            "django.core.files.storage.FileSystemStorage"
        ),
    },

    "staticfiles": {
        "BACKEND": (
            "whitenoise.storage."
            "CompressedManifestStaticFilesStorage"
            if not DEBUG
            else
            "django.contrib.staticfiles.storage.StaticFilesStorage"
        ),
    },
}


# ============================================================
# MEDIA FILES
# ============================================================

MEDIA_URL = "/media/"

MEDIA_ROOT = BASE_DIR / "media"

# Uploaded profile pictures, group images and receipts are served by Django
# itself (see config/urls.py).  On hosts with an ephemeral disk (e.g. Render's
# free tier) uploads disappear on redeploy; point ``STORAGES["default"]`` at
# object storage for permanent files.
SERVE_MEDIA = env_bool("DJANGO_SERVE_MEDIA", True)


# ============================================================
# FILE UPLOAD LIMITS
# ============================================================

DATA_UPLOAD_MAX_MEMORY_SIZE = env_int(
    "DATA_UPLOAD_MAX_MEMORY_SIZE",
    5 * 1024 * 1024
)

FILE_UPLOAD_MAX_MEMORY_SIZE = env_int(
    "FILE_UPLOAD_MAX_MEMORY_SIZE",
    5 * 1024 * 1024
)


# ============================================================
# DEFAULT PRIMARY KEY
# ============================================================

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# ============================================================
# PRODUCTION SECURITY
# ============================================================

SECURE_CONTENT_TYPE_NOSNIFF = True

SECURE_REFERRER_POLICY = "same-origin"

X_FRAME_OPTIONS = "DENY"

SESSION_COOKIE_HTTPONLY = True


if not DEBUG:

    # HTTPS redirection
    SECURE_SSL_REDIRECT = env_bool(
        "DJANGO_SECURE_SSL_REDIRECT",
        True
    )

    # Secure cookies
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

    # HSTS
    SECURE_HSTS_SECONDS = env_int(
        "DJANGO_SECURE_HSTS_SECONDS",
        3600
    )

    SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool(
        "DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS",
        False
    )

    SECURE_HSTS_PRELOAD = env_bool(
        "DJANGO_SECURE_HSTS_PRELOAD",
        False
    )


# Render HTTPS reverse proxy
if env_bool(
    "DJANGO_TRUST_X_FORWARDED_PROTO",
    default=bool(os.environ.get("RENDER"))
):
    SECURE_PROXY_SSL_HEADER = (
        "HTTP_X_FORWARDED_PROTO",
        "https"
    )
