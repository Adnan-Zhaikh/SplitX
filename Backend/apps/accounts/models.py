"""
Accounts models: the custom SplitX user and per-user settings.

``User`` extends ``AbstractUser`` so Django's password hashing, permissions and
admin integration keep working, while authentication is keyed on ``email``.
``UserSettings`` stores the user's currency, notification and locale
preferences.  A settings row is created automatically for every new user.
"""

import secrets
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils.text import slugify

# Accepts international numbers such as "+1 (555) 010-9999" or "0712345678".
PHONE_VALIDATOR = RegexValidator(
    regex=r"^\+?[0-9][0-9\s\-().]{5,24}$",
    message=(
        "Enter a valid phone number: 6-25 digits, optionally starting with +, "
        "and may contain spaces, dashes, dots or parentheses."
    ),
)


def validate_timezone_name(value: str) -> None:
    """Validate an IANA timezone name such as ``UTC`` or ``Africa/Nairobi``."""
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValidationError(
            "Unknown timezone. Use an IANA timezone name such as 'UTC' or 'Africa/Nairobi'."
        ) from None


class UserManager(BaseUserManager):
    """Manager that uses email as the login identifier and auto-creates usernames."""

    use_in_migrations = True

    @classmethod
    def normalize_email(cls, email):
        """Normalise and lowercase the whole address so lookups are case-insensitive."""
        email = super().normalize_email((email or "").strip())
        return email.lower()

    def generate_username(self, email: str) -> str:
        """Build a unique username from the email local part."""
        local_part = (email or "").split("@", 1)[0]
        base = slugify(local_part)[:30].strip("-_") or "user"
        candidate = base
        while self.filter(username__iexact=candidate).exists():
            candidate = f"{base}-{secrets.token_hex(3)}"
        return candidate

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("The email address must be provided.")

        email = self.normalize_email(email)
        username = (extra_fields.pop("username", None) or "").strip()
        if not username:
            username = self.generate_username(email)

        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("full_name", "")

        user = self.model(email=email, username=username, **extra_fields)
        if password is not None:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_user(self, email=None, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email=None, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")
        if password is None:
            raise ValueError("Superuser must have a password.")

        return self._create_user(email, password, **extra_fields)


class User(AbstractUser):
    """SplitX account. Login is performed with ``email`` + password."""

    email = models.EmailField("email address", unique=True, max_length=254)
    full_name = models.CharField(max_length=255, blank=True, default="")
    phone_number = models.CharField(
        max_length=32,
        blank=True,
        default="",
        validators=[PHONE_VALIDATOR],
    )
    profile_picture = models.ImageField(
        upload_to="profile_pictures/",
        blank=True,
        null=True,
    )
    avatar_preset = models.CharField(max_length=32, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        verbose_name = "user"
        verbose_name_plural = "users"

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.__class__.objects.normalize_email(self.email)
        if self.full_name:
            self.full_name = self.full_name.strip()
        if self.username:
            self.username = self.username.strip()
        super().save(*args, **kwargs)

    def get_full_name(self) -> str:
        return self.full_name or super().get_full_name()

    def get_short_name(self) -> str:
        return self.full_name.split()[0] if self.full_name else self.get_username()

    def __str__(self) -> str:
        return self.full_name or self.email or self.username


class UserSettings(models.Model):
    """Currency, notification and locale preferences for a user."""

    class Currency(models.TextChoices):
        USD = "USD", "US Dollar"
        EUR = "EUR", "Euro"
        GBP = "GBP", "British Pound"
        INR = "INR", "Indian Rupee"
        JPY = "JPY", "Japanese Yen"
        CAD = "CAD", "Canadian Dollar"
        AUD = "AUD", "Australian Dollar"
        CHF = "CHF", "Swiss Franc"
        CNY = "CNY", "Chinese Yuan"
        BRL = "BRL", "Brazilian Real"
        NGN = "NGN", "Nigerian Naira"
        ZAR = "ZAR", "South African Rand"
        KES = "KES", "Kenyan Shilling"
        AED = "AED", "UAE Dirham"
        SGD = "SGD", "Singapore Dollar"

    class Language(models.TextChoices):
        EN = "en", "English"
        ES = "es", "Spanish"
        FR = "fr", "French"
        DE = "de", "German"
        PT = "pt", "Portuguese"
        HI = "hi", "Hindi"

    user = models.OneToOneField(
        "accounts.User",
        on_delete=models.CASCADE,
        related_name="settings",
    )
    currency = models.CharField(
        max_length=3,
        choices=Currency.choices,
        default=Currency.USD,
    )
    email_notifications = models.BooleanField(default=True)
    push_notifications = models.BooleanField(default=True)
    settlement_reminders = models.BooleanField(default=True)
    language = models.CharField(
        max_length=10,
        choices=Language.choices,
        default=Language.EN,
    )
    timezone = models.CharField(max_length=64, default="UTC")
    # Privacy / security preferences.  ``two_factor_enabled`` records the user's
    # preference; enabling real 2FA enforcement requires an additional factor
    # setup step outside this preference flag.
    profile_visible_to_group_members = models.BooleanField(default=True)
    two_factor_enabled = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "user settings"
        verbose_name_plural = "user settings"

    def __str__(self) -> str:
        return f"Settings for {self.user.email}"


@receiver(post_save, sender=User)
def create_user_settings(sender, instance, created, raw=False, using=None, **kwargs):
    """Ensure every newly created user has a settings row."""
    if created and not raw:
        UserSettings.objects.using(using).get_or_create(user=instance)
