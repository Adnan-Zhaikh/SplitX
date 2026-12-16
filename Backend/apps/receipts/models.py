"""
Receipt model for the OCR scanner.

Receipts are uploaded to a group (only active group members may upload or
view them), stored under ``MEDIA_ROOT/receipts/`` and processed with Tesseract
through ``ocr_service.py``.  OCR never creates an expense: the extracted
values are only a draft until a user reviews/corrects them via the confirm
endpoint, and an expense can only be linked to a confirmed receipt.
"""

from decimal import Decimal

from django.conf import settings
from django.db import models


class Receipt(models.Model):
    """An uploaded receipt image plus OCR-extracted draft information."""

    class OCRStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSED = "processed", "Processed"
        FAILED = "failed", "Failed"

    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="uploaded_receipts",
    )
    group = models.ForeignKey(
        "groups.Group",
        on_delete=models.CASCADE,
        related_name="receipts",
    )
    image = models.ImageField(upload_to="receipts/", max_length=255)
    merchant_name = models.CharField(max_length=200, blank=True, default="")
    receipt_date = models.DateField(null=True, blank=True)
    extracted_total = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
    )
    ocr_status = models.CharField(
        max_length=10,
        choices=OCRStatus.choices,
        default=OCRStatus.PENDING,
    )
    raw_text = models.TextField(blank=True, default="")
    ocr_error = models.CharField(max_length=255, blank=True, default="")
    is_confirmed = models.BooleanField(default=False)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    ocr_status__in=["pending", "processed", "failed"]
                ),
                name="receipt_ocr_status_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(extracted_total__isnull=True)
                | models.Q(extracted_total__gt=Decimal("0")),
                name="receipt_extracted_total_positive",
            ),
        ]
        indexes = [
            models.Index(
                fields=["group", "-created_at"],
                name="receipt_group_created_idx",
            ),
            models.Index(
                fields=["uploaded_by", "-created_at"],
                name="receipt_uploader_created_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"Receipt {self.pk} for group {self.group_id} ({self.ocr_status})"
