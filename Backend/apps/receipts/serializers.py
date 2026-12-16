"""
Serializers for receipt upload, OCR results and confirmation.

* ``ReceiptScanSerializer`` validates the multipart upload (image + group).
* ``ReceiptConfirmSerializer`` validates the reviewed/corrected OCR fields sent
  to ``POST /api/receipts/{id}/confirm/``.
* ``ReceiptSerializer`` shapes receipt responses with canonical snake_case
  fields plus camelCase aliases used by the frontend.
"""

from decimal import Decimal

from django.conf import settings
from django.core.files.uploadedfile import UploadedFile
from rest_framework import serializers

from apps.accounts.serializers import AliasInputMixin
from apps.groups.models import Group
from apps.groups.serializers import MemberUserSerializer

from .models import Receipt

DEFAULT_MAX_RECEIPT_IMAGE_SIZE = 10 * 1024 * 1024  # 10 MB
ALLOWED_RECEIPT_IMAGE_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
    "image/tiff",
    "image/bmp",
}


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------


class ReceiptSerializer(serializers.ModelSerializer):
    """Receipt representation returned by scan/list/detail/confirm."""

    group = serializers.IntegerField(source="group_id", read_only=True)
    groupId = serializers.IntegerField(source="group_id", read_only=True)
    group_name = serializers.CharField(source="group.name", read_only=True)
    groupName = serializers.CharField(source="group.name", read_only=True)

    uploaded_by = serializers.IntegerField(source="uploaded_by_id", read_only=True)
    uploadedBy = serializers.IntegerField(source="uploaded_by_id", read_only=True)
    uploader = MemberUserSerializer(source="uploaded_by", read_only=True)

    image_url = serializers.SerializerMethodField()
    imageUrl = serializers.SerializerMethodField()

    merchant_name = serializers.CharField(read_only=True)
    merchantName = serializers.CharField(source="merchant_name", read_only=True)
    merchant = serializers.CharField(source="merchant_name", read_only=True)
    receipt_date = serializers.DateField(read_only=True, allow_null=True)
    receiptDate = serializers.DateField(source="receipt_date", read_only=True, allow_null=True)

    extracted_total = serializers.DecimalField(
        max_digits=14, decimal_places=2, read_only=True, allow_null=True
    )
    extractedTotal = serializers.DecimalField(
        source="extracted_total", max_digits=14, decimal_places=2, read_only=True, allow_null=True
    )
    total = serializers.DecimalField(
        source="extracted_total", max_digits=14, decimal_places=2, read_only=True, allow_null=True
    )

    ocr_status = serializers.CharField(read_only=True)
    ocrStatus = serializers.CharField(source="ocr_status", read_only=True)
    status = serializers.CharField(source="ocr_status", read_only=True)
    raw_text = serializers.CharField(read_only=True)
    rawText = serializers.CharField(source="raw_text", read_only=True)
    ocr_error = serializers.CharField(read_only=True)
    ocrError = serializers.CharField(source="ocr_error", read_only=True)

    is_confirmed = serializers.BooleanField(read_only=True)
    isConfirmed = serializers.BooleanField(source="is_confirmed", read_only=True)
    needs_review = serializers.SerializerMethodField()
    needsReview = serializers.SerializerMethodField()
    confirmed_at = serializers.DateTimeField(read_only=True, allow_null=True)
    confirmedAt = serializers.DateTimeField(source="confirmed_at", read_only=True, allow_null=True)

    created_at = serializers.DateTimeField(read_only=True)
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)

    expense_id = serializers.SerializerMethodField()
    expenseId = serializers.SerializerMethodField()

    class Meta:
        model = Receipt
        fields = (
            "id",
            "group",
            "groupId",
            "group_name",
            "groupName",
            "uploaded_by",
            "uploadedBy",
            "uploader",
            "image",
            "image_url",
            "imageUrl",
            "merchant_name",
            "merchantName",
            "merchant",
            "receipt_date",
            "receiptDate",
            "extracted_total",
            "extractedTotal",
            "total",
            "ocr_status",
            "ocrStatus",
            "status",
            "raw_text",
            "rawText",
            "ocr_error",
            "ocrError",
            "is_confirmed",
            "isConfirmed",
            "needs_review",
            "needsReview",
            "confirmed_at",
            "confirmedAt",
            "created_at",
            "createdAt",
            "updated_at",
            "updatedAt",
            "expense_id",
            "expenseId",
        )
        read_only_fields = fields

    def get_image_url(self, obj):
        if not obj.image:
            return None
        try:
            url = obj.image.url
        except ValueError:
            return None
        request = self.context.get("request")
        return request.build_absolute_uri(url) if request is not None else url

    def get_imageUrl(self, obj):
        return self.get_image_url(obj)

    def get_needs_review(self, obj):
        return not obj.is_confirmed

    def get_needsReview(self, obj):
        return self.get_needs_review(obj)

    def _linked_expense_id(self, obj):
        # Uses the prefetched ``expenses`` cache when available (receipt views
        # prefetch it) to avoid an extra query per receipt.
        try:
            expenses = list(obj.expenses.all())
        except Exception:
            return None
        if not expenses:
            return None
        first = min(expenses, key=lambda expense: expense.pk)
        return first.pk

    def get_expense_id(self, obj):
        return self._linked_expense_id(obj)

    def get_expenseId(self, obj):
        return self.get_expense_id(obj)


# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------


class ReceiptScanSerializer(AliasInputMixin, serializers.Serializer):
    """Validate ``POST /api/receipts/scan/`` multipart input."""

    input_aliases = {
        "groupId": "group",
        "group_id": "group",
        "receiptImage": "image",
        "file": "image",
    }

    image = serializers.ImageField(write_only=True)
    group = serializers.PrimaryKeyRelatedField(
        queryset=Group.objects.all(), write_only=True
    )

    def validate_image(self, value: UploadedFile):
        max_size = int(
            getattr(settings, "MAX_RECEIPT_IMAGE_SIZE", DEFAULT_MAX_RECEIPT_IMAGE_SIZE)
        )
        size = getattr(value, "size", 0)
        if size <= 0:
            raise serializers.ValidationError("The uploaded image is empty.")
        if size > max_size:
            limit_mb = max_size / (1024 * 1024)
            raise serializers.ValidationError(
                f"Receipt image must be {limit_mb:g} MB or smaller."
            )
        content_type = (getattr(value, "content_type", "") or "").lower()
        if content_type and content_type not in ALLOWED_RECEIPT_IMAGE_TYPES:
            raise serializers.ValidationError(
                "Unsupported image type. Use JPEG, PNG, WEBP, TIFF or BMP."
            )
        return value


class ReceiptConfirmSerializer(AliasInputMixin, serializers.Serializer):
    """Validate reviewed/corrected OCR fields sent to the confirm endpoint.

    All fields are optional: omitted fields keep the OCR-extracted value.
    """

    input_aliases = {
        "merchantName": "merchant_name",
        "merchant": "merchant_name",
        "receiptDate": "receipt_date",
        "date": "receipt_date",
        "extractedTotal": "extracted_total",
        "total": "extracted_total",
        "amount": "extracted_total",
    }

    merchant_name = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, max_length=200
    )
    receipt_date = serializers.DateField(required=False, allow_null=True)
    extracted_total = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=Decimal("0.01"),
        required=False,
        allow_null=True,
    )

    def validate_merchant_name(self, value):
        if value is None:
            return ""
        cleaned = " ".join(str(value).split())
        if len(cleaned) > 200:
            raise serializers.ValidationError(
                "Merchant name must be at most 200 characters."
            )
        return cleaned

    def validate(self, attrs):
        attrs = super().validate(attrs)
        return attrs
