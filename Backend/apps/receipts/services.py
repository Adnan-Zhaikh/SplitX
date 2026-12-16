"""
Business logic for receipt scanning and confirmation.

Scanning stores the uploaded image, runs Tesseract OCR synchronously and saves
the *draft* extracted values on the receipt.  It never creates an ``Expense``.
A group member must review/correct the draft through :func:`confirm_receipt`;
only a confirmed receipt can be attached to an expense (enforced by
``apps.expenses.services.validate_receipt_for_expense``).
"""

import logging
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.expenses.services import GroupMembershipRequired
from apps.groups.services import get_active_membership

from . import ocr_service
from .models import Receipt

logger = logging.getLogger(__name__)

MONEY_QUANTUM = Decimal("0.01")


def _require_membership(group, user):
    membership = get_active_membership(group, user)
    if membership is None:
        raise GroupMembershipRequired()
    return membership


def _clean_ocr_result(result) -> dict:
    """Sanitise OCR output before it is persisted (OCR is untrusted input)."""
    result = result or {}

    merchant = result.get("merchant_name") or ""
    merchant = " ".join(str(merchant).split())[:200]

    receipt_date = result.get("receipt_date")
    if not hasattr(receipt_date, "year"):
        receipt_date = None

    total = result.get("extracted_total")
    cleaned_total = None
    if total is not None and not isinstance(total, bool):
        try:
            candidate = total if isinstance(total, Decimal) else Decimal(str(total))
            if candidate.is_finite() and candidate > 0:
                cleaned_total = candidate.quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)
        except (InvalidOperation, TypeError, ValueError):
            cleaned_total = None

    raw_text = result.get("raw_text") or ""
    return {
        "merchant_name": merchant,
        "receipt_date": receipt_date,
        "extracted_total": cleaned_total,
        "raw_text": str(raw_text),
    }


def create_and_scan_receipt(*, user, group, image) -> Receipt:
    """Create a receipt draft for ``group`` and run OCR on its image."""
    _require_membership(group, user)

    receipt = Receipt.objects.create(
        uploaded_by=user,
        group=group,
        image=image,
        ocr_status=Receipt.OCRStatus.PENDING,
    )

    try:
        with receipt.image.open("rb") as image_file:
            result = ocr_service.run_receipt_ocr(image_file)
    except ocr_service.OcrEngineUnavailable as exc:
        _store_failure(receipt, str(exc))
    except ocr_service.OcrError as exc:
        _store_failure(receipt, str(exc))
    except Exception:  # pragma: no cover - defensive, OCR must not break uploads
        logger.exception("Unexpected error while scanning receipt %s", receipt.pk)
        _store_failure(receipt, "Unexpected OCR error while processing the receipt.")
    else:
        cleaned = _clean_ocr_result(result)
        receipt.merchant_name = cleaned["merchant_name"]
        receipt.receipt_date = cleaned["receipt_date"]
        receipt.extracted_total = cleaned["extracted_total"]
        receipt.raw_text = cleaned["raw_text"]
        receipt.ocr_status = Receipt.OCRStatus.PROCESSED
        receipt.ocr_error = ""
        receipt.save(
            update_fields=[
                "merchant_name",
                "receipt_date",
                "extracted_total",
                "raw_text",
                "ocr_status",
                "ocr_error",
                "updated_at",
            ]
        )
    return receipt


def _store_failure(receipt, message: str) -> None:
    receipt.ocr_status = Receipt.OCRStatus.FAILED
    receipt.raw_text = ""
    receipt.merchant_name = ""
    receipt.receipt_date = None
    receipt.extracted_total = None
    receipt.ocr_error = (message or "OCR failed.")[:255]
    receipt.save(
        update_fields=[
            "ocr_status",
            "raw_text",
            "merchant_name",
            "receipt_date",
            "extracted_total",
            "ocr_error",
            "updated_at",
        ]
    )


def confirm_receipt(*, receipt, user, data) -> Receipt:
    """Save reviewed/corrected OCR values and mark the receipt confirmed.

    Omitted fields keep their current values.  A positive total is required.
    Confirmation only finalises the receipt draft; creating an expense remains
    an explicit ``POST /api/expenses/`` request.
    """
    _require_membership(receipt.group, user)

    with transaction.atomic():
        locked = Receipt.objects.select_for_update().get(pk=receipt.pk)

        if "merchant_name" in data:
            merchant = data.get("merchant_name") or ""
            locked.merchant_name = " ".join(str(merchant).split())[:200]
        if "receipt_date" in data:
            locked.receipt_date = data.get("receipt_date")
        if "extracted_total" in data:
            total = data.get("extracted_total")
            if total is None:
                locked.extracted_total = None
            else:
                candidate = total if isinstance(total, Decimal) else Decimal(str(total))
                locked.extracted_total = candidate.quantize(
                    MONEY_QUANTUM, rounding=ROUND_HALF_UP
                )

        if locked.extracted_total is None or locked.extracted_total <= 0:
            raise ValidationError(
                {
                    "extracted_total": [
                        "A positive receipt total is required to confirm the receipt."
                    ]
                }
            )

        locked.is_confirmed = True
        locked.confirmed_at = timezone.now()
        locked.save(
            update_fields=[
                "merchant_name",
                "receipt_date",
                "extracted_total",
                "is_confirmed",
                "confirmed_at",
                "updated_at",
            ]
        )
    return locked
