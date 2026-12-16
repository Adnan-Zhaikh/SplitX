"""
Tests for the receipts app (Task 3): OCR parsing helpers, upload validation,
scan/list/detail/confirm API, permissions and model constraints.

Run with:
    python manage.py test apps.receipts -v 2

Tesseract is not required: OCR calls are mocked in the API tests and the
missing-engine path is exercised explicitly.  Uploaded files are written to a
temporary directory, never to the project's ``media/`` folder.
"""

import os
import subprocess
import sys
import tempfile
from datetime import date
from decimal import Decimal
from io import BytesIO
from unittest import mock

import pytesseract
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.test import override_settings
from django.utils import timezone
from PIL import Image
from rest_framework import status
from rest_framework.test import APITestCase

from apps.expenses.models import Expense
from apps.groups.models import Group, GroupMember

from . import ocr_service
from .models import Receipt

User = get_user_model()

SCAN_URL = "/api/receipts/scan/"
RECEIPTS_URL = "/api/receipts/"


def detail_url(pk):
    return f"/api/receipts/{pk}/"


def confirm_url(pk):
    return f"/api/receipts/{pk}/confirm/"


def make_image_file(
    name="receipt.png",
    content_type="image/png",
    image_format="PNG",
    size=(64, 96),
    color=(255, 255, 255),
    padding_bytes=0,
):
    buffer = BytesIO()
    Image.new("RGB", size, color).save(buffer, format=image_format)
    data = buffer.getvalue() + (b"\x00" * padding_bytes)
    return SimpleUploadedFile(name, data, content_type=content_type)


def png_bytes(size=(32, 32), color=(255, 255, 255)):
    buffer = BytesIO()
    Image.new("RGB", size, color).save(buffer, format="PNG")
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# OCR service: pure parsing helpers
# ---------------------------------------------------------------------------


class ReceiptParsingTests(TestCase):
    SAMPLE_TEXT = """JOE'S COFFEE SHOP
123 Main Street
Tel: 555-0100
Date: 16/12/2026 14:32
Cashier: Amy
2 Latte            8.50
1 Muffin           3.25
SUBTOTAL          11.75
TAX                0.94
TOTAL            $12.69
VISA            $12.69
Thank you!
"""

    def test_parse_receipt_text_extracts_merchant_date_and_total(self):
        parsed = ocr_service.parse_receipt_text(self.SAMPLE_TEXT)
        self.assertEqual(parsed["merchant_name"], "JOE'S COFFEE SHOP")
        self.assertEqual(parsed["receipt_date"], date(2026, 12, 16))
        self.assertEqual(parsed["extracted_total"], Decimal("12.69"))

    def test_parse_receipt_text_with_empty_input(self):
        parsed = ocr_service.parse_receipt_text("")
        self.assertEqual(
            parsed,
            {"merchant_name": "", "receipt_date": None, "extracted_total": None},
        )

    def test_parse_amount_token_formats(self):
        cases = {
            "12.69": Decimal("12.69"),
            "1,234.56": Decimal("1234.56"),
            "1.234,56": Decimal("1234.56"),
            "12,50": Decimal("12.50"),
            "1.234": Decimal("1234.00"),
            "1 234,56": Decimal("1234.56"),
            "$12.69": Decimal("12.69"),
            "EUR 45.00": Decimal("45.00"),
            "Rs 450.00": Decimal("450.00"),
            "24.5": Decimal("24.50"),
            "0": Decimal("0.00"),
        }
        for token, expected in cases.items():
            with self.subTest(token=token):
                self.assertEqual(ocr_service.parse_amount_token(token), expected)

    def test_parse_amount_token_rejects_invalid_values(self):
        for token in (None, "", "abc", "-5.00", "12.69.99x"):
            with self.subTest(token=token):
                self.assertIsNone(ocr_service.parse_amount_token(token))

    def test_extract_total_prefers_grand_total(self):
        cases = {
            "TOTAL 3 ITEMS 24.50": Decimal("24.50"),
            "Grand Total: EUR 1.234,56": Decimal("1234.56"),
            "Subtotal 10.00\nTotal 10.50": Decimal("10.50"),
            "Amount Due Rs 450.00": Decimal("450.00"),
            "Balance Due: $5": Decimal("5.00"),
            "GRAND TOTAL (incl. tax) 27.50": Decimal("27.50"),
            "TOTAL DUE 2 ITEMS 10.00 25.00": Decimal("25.00"),
            "total savings 3.00\nTOTAL 20.00": Decimal("20.00"),
            "Subtotal 10.00\nTax 1.00\nTOTAL 11.00\nCash 20.00\nCHANGE 9.00": Decimal("11.00"),
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(ocr_service.extract_total(text), expected)

    def test_extract_total_ignores_non_total_lines(self):
        text = (
            "TOTAL ITEMS 3\n"
            "TOTAL QTY 5\n"
            "TOTAL TAX 1.20\n"
            "TOTAL SAVINGS 3.00\n"
            "TOTAL UNITS 2\n"
            "Subtotal 10.00\n"
        )
        self.assertIsNone(ocr_service.extract_total(text))
        self.assertIsNone(ocr_service.extract_total(""))
        self.assertIsNone(ocr_service.extract_total("Just some text"))

    def test_extract_receipt_date_variants(self):
        cases = {
            "2026-12-16": date(2026, 12, 16),
            "Date 16/12/2026": date(2026, 12, 16),
            "Date 12/16/2026": date(2026, 12, 16),
            "16 Dec 2026": date(2026, 12, 16),
            "December 16, 2026": date(2026, 12, 16),
            "16-12-26": date(2026, 12, 16),
            "Purchased: 03/04/2025": date(2025, 4, 3),
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(ocr_service.extract_receipt_date(text), expected)

    def test_extract_receipt_date_respects_day_first(self):
        self.assertEqual(
            ocr_service.extract_receipt_date("05/06/2026", day_first=True),
            date(2026, 6, 5),
        )
        self.assertEqual(
            ocr_service.extract_receipt_date("05/06/2026", day_first=False),
            date(2026, 5, 6),
        )
        with override_settings(RECEIPT_DATE_DAYFIRST=False):
            self.assertEqual(
                ocr_service.extract_receipt_date("05/06/2026"), date(2026, 5, 6)
            )

    def test_extract_receipt_date_skips_expiry_lines(self):
        text = "Expiry 01/02/2027\nBest before 02/03/2028\nDate: 16/12/2026"
        self.assertEqual(ocr_service.extract_receipt_date(text), date(2026, 12, 16))

    def test_extract_receipt_date_returns_none_without_date(self):
        self.assertIsNone(ocr_service.extract_receipt_date("Total 10.00"))
        self.assertIsNone(ocr_service.extract_receipt_date(""))
        self.assertIsNone(ocr_service.extract_receipt_date("Date 99/99/2026"))
        self.assertIsNone(ocr_service.extract_receipt_date("Date 16/12/1850"))

    def test_extract_merchant_name_skips_headers_and_addresses(self):
        cases = {
            self.SAMPLE_TEXT: "JOE'S COFFEE SHOP",
            "RECEIPT\nWalmart\nDate 01/02/2026": "Walmart",
            "123 Main St\nTel 555\nJoe's Cafe\nDate 1/2/2026": "Joe's Cafe",
            "INVOICE\nwww.example.com\nGreen Grocer\nTOTAL 10.00": "Green Grocer",
            "Thank you!\nBlue Bakery 12.50\nTotal 12.50": "Blue Bakery",
            "": "",
            "12345\n67890": "",
            "Tel: 555-0100\nStore #4": "",
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(ocr_service.extract_merchant_name(text), expected)

    def test_extract_merchant_name_truncates_to_200_chars(self):
        long_name = "A" * 250
        self.assertEqual(len(ocr_service.extract_merchant_name(long_name)), 200)


class OcrEngineTests(TestCase):
    def test_preprocess_image_returns_grayscale_upscaled_small_image(self):
        source = Image.new("RGB", (20, 10), (200, 100, 50))
        prepared = ocr_service.preprocess_image(source)
        self.assertEqual(prepared.mode, "L")
        self.assertEqual(prepared.size, (50, 25))

    def test_preprocess_image_downscales_large_image(self):
        source = Image.new("RGB", (5000, 1000), (255, 255, 255))
        prepared = ocr_service.preprocess_image(source)
        self.assertEqual(prepared.mode, "L")
        self.assertEqual(prepared.size, (2500, 500))

    def test_preprocess_image_accepts_file_like(self):
        prepared = ocr_service.preprocess_image(BytesIO(png_bytes((40, 40))))
        self.assertEqual(prepared.mode, "L")

    def test_extract_text_calls_pytesseract_with_settings(self):
        seen = {}

        def fake_image_to_string(image, lang=None, config=None, timeout=None):
            seen["mode"] = image.mode
            seen["lang"] = lang
            seen["config"] = config
            seen["timeout"] = timeout
            return "STORE\nTOTAL 10.00\n"

        with override_settings(
            TESSERACT_CMD="",
            RECEIPT_OCR_LANGUAGE="eng",
            RECEIPT_OCR_CONFIG="--psm 6",
            RECEIPT_OCR_TIMEOUT=12,
        ):
            with mock.patch.object(
                ocr_service.pytesseract,
                "image_to_string",
                side_effect=fake_image_to_string,
            ):
                text = ocr_service.extract_text(BytesIO(png_bytes()))
        self.assertIn("TOTAL 10.00", text)
        self.assertEqual(seen["mode"], "L")
        self.assertEqual(seen["lang"], "eng")
        self.assertEqual(seen["config"], "--psm 6")
        self.assertEqual(seen["timeout"], 12)

    def test_extract_text_maps_missing_tesseract_to_engine_unavailable(self):
        with mock.patch.object(
            ocr_service.pytesseract,
            "image_to_string",
            side_effect=pytesseract.TesseractNotFoundError(),
        ):
            with self.assertRaises(ocr_service.OcrEngineUnavailable) as ctx:
                ocr_service.extract_text(BytesIO(png_bytes()))
        self.assertIn("not installed", str(ctx.exception))

    def test_extract_text_maps_tesseract_errors_and_timeouts(self):
        with mock.patch.object(
            ocr_service.pytesseract,
            "image_to_string",
            side_effect=pytesseract.TesseractError(1, "bad image"),
        ):
            with self.assertRaises(ocr_service.OcrError) as ctx:
                ocr_service.extract_text(BytesIO(png_bytes()))
        self.assertNotIsInstance(ctx.exception, ocr_service.OcrEngineUnavailable)

        with mock.patch.object(
            ocr_service.pytesseract,
            "image_to_string",
            side_effect=subprocess.TimeoutExpired(cmd="tesseract", timeout=30),
        ):
            with self.assertRaises(ocr_service.OcrError):
                ocr_service.extract_text(BytesIO(png_bytes()))

    def test_extract_text_maps_unreadable_image_to_ocr_error(self):
        with self.assertRaises(ocr_service.OcrError):
            ocr_service.extract_text(BytesIO(b"definitely not an image"))

    def test_run_receipt_ocr_combines_text_and_parsed_fields(self):
        with mock.patch.object(
            ocr_service,
            "extract_text",
            return_value=ReceiptParsingTests.SAMPLE_TEXT,
        ):
            result = ocr_service.run_receipt_ocr(BytesIO(png_bytes()))
        self.assertEqual(result["raw_text"], ReceiptParsingTests.SAMPLE_TEXT)
        self.assertEqual(result["merchant_name"], "JOE'S COFFEE SHOP")
        self.assertEqual(result["receipt_date"], date(2026, 12, 16))
        self.assertEqual(result["extracted_total"], Decimal("12.69"))

    def test_configure_tesseract_uses_configured_command(self):
        with mock.patch.object(pytesseract.pytesseract, "tesseract_cmd", "tesseract"):
            with override_settings(TESSERACT_CMD=r"C:\Tools\Tesseract\tesseract.exe"):
                self.assertEqual(
                    ocr_service.configure_tesseract(),
                    r"C:\Tools\Tesseract\tesseract.exe",
                )
                self.assertEqual(
                    pytesseract.pytesseract.tesseract_cmd,
                    r"C:\Tools\Tesseract\tesseract.exe",
                )
                # A non-existent path is reported as unavailable.
                self.assertFalse(ocr_service.is_engine_available())

            with override_settings(TESSERACT_CMD=sys.executable):
                self.assertTrue(ocr_service.is_engine_available())


# ---------------------------------------------------------------------------
# Receipt API tests
# ---------------------------------------------------------------------------


class ReceiptAPITestBase(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user(
            email="admin@example.com", full_name="Ada Admin", password=None
        )
        cls.member = User.objects.create_user(
            email="member@example.com", full_name="Mia Member", password=None
        )
        cls.member2 = User.objects.create_user(
            email="member2@example.com", full_name="Max Member", password=None
        )
        cls.removed = User.objects.create_user(
            email="removed@example.com", full_name="Rita Removed", password=None
        )
        cls.outsider = User.objects.create_user(
            email="outsider@example.com", full_name="Oscar Outsider", password=None
        )

        cls.group = Group.objects.create(
            name="Trip", currency="USD", created_by=cls.admin
        )
        GroupMember.objects.create(
            group=cls.group, user=cls.admin, role=GroupMember.Role.ADMIN, is_active=True
        )
        GroupMember.objects.create(
            group=cls.group, user=cls.member, role=GroupMember.Role.MEMBER, is_active=True
        )
        GroupMember.objects.create(
            group=cls.group, user=cls.member2, role=GroupMember.Role.MEMBER, is_active=True
        )
        GroupMember.objects.create(
            group=cls.group, user=cls.removed, role=GroupMember.Role.MEMBER, is_active=False
        )

        cls.other_group = Group.objects.create(
            name="Office", currency="EUR", created_by=cls.outsider
        )
        GroupMember.objects.create(
            group=cls.other_group,
            user=cls.outsider,
            role=GroupMember.Role.ADMIN,
            is_active=True,
        )

    def setUp(self):
        self._media_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._media_dir.cleanup)
        self._media_override = override_settings(MEDIA_ROOT=self._media_dir.name)
        self._media_override.enable()
        self.addCleanup(self._media_override.disable)

    def auth(self, user):
        self.client.force_authenticate(user=user)

    def make_receipt(self, *, uploader=None, group=None, **overrides):
        defaults = {
            "uploaded_by": uploader or self.member,
            "group": group or self.group,
            "image": "receipts/existing.png",
        }
        defaults.update(overrides)
        return Receipt.objects.create(**defaults)

    OCR_RESULT = {
        "raw_text": "JOE'S COFFEE SHOP\nDate: 16/12/2026\nTOTAL $12.69\n",
        "merchant_name": "JOE'S COFFEE SHOP",
        "receipt_date": date(2026, 12, 16),
        "extracted_total": Decimal("12.69"),
    }

    def scan(
        self,
        *,
        user=None,
        group=None,
        image=None,
        group_key="group",
        ocr_result=None,
        ocr_exception=None,
        extra=None,
    ):
        self.auth(user or self.member)
        group = group or self.group
        payload = {
            group_key: group.id,
            "image": image if image is not None else make_image_file(),
        }
        if extra:
            payload.update(extra)
        patcher = mock.patch(
            "apps.receipts.ocr_service.run_receipt_ocr",
            return_value=self.OCR_RESULT if ocr_result is None else ocr_result,
            side_effect=ocr_exception,
        )
        with patcher:
            return self.client.post(SCAN_URL, payload, format="multipart")


class ReceiptScanAPITests(ReceiptAPITestBase):
    def test_scan_requires_authentication(self):
        response = self.client.post(
            SCAN_URL, {"group": self.group.id, "image": make_image_file()}, format="multipart"
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(Receipt.objects.count(), 0)

    def test_scan_returns_ocr_draft_and_never_creates_expense(self):
        response = self.scan(user=self.member)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        data = response.data
        self.assertEqual(data["group"], self.group.id)
        self.assertEqual(data["groupId"], self.group.id)
        self.assertEqual(data["groupName"], "Trip")
        self.assertEqual(data["uploaded_by"], self.member.id)
        self.assertEqual(data["uploadedBy"], self.member.id)
        self.assertEqual(data["uploader"]["email"], "member@example.com")
        self.assertEqual(data["merchant_name"], "JOE'S COFFEE SHOP")
        self.assertEqual(data["merchantName"], "JOE'S COFFEE SHOP")
        self.assertEqual(data["merchant"], "JOE'S COFFEE SHOP")
        self.assertEqual(data["receipt_date"], "2026-12-16")
        self.assertEqual(data["receiptDate"], "2026-12-16")
        self.assertEqual(data["extracted_total"], "12.69")
        self.assertEqual(data["extractedTotal"], "12.69")
        self.assertEqual(data["total"], "12.69")
        self.assertEqual(data["ocr_status"], "processed")
        self.assertEqual(data["ocrStatus"], "processed")
        self.assertEqual(data["status"], "processed")
        self.assertEqual(data["raw_text"], self.OCR_RESULT["raw_text"])
        self.assertEqual(data["ocr_error"], "")
        self.assertFalse(data["is_confirmed"])
        self.assertFalse(data["isConfirmed"])
        self.assertTrue(data["needs_review"])
        self.assertTrue(data["needsReview"])
        self.assertIsNone(data["confirmed_at"])
        self.assertIsNone(data["expense_id"])
        self.assertIsNone(data["expenseId"])
        self.assertIn("/media/receipts/", data["image"])
        self.assertTrue(data["image"].startswith("http://testserver/media/receipts/"))
        self.assertEqual(data["imageUrl"], data["image"])

        receipt = Receipt.objects.get(pk=data["id"])
        self.assertEqual(receipt.uploaded_by, self.member)
        self.assertEqual(receipt.group, self.group)
        self.assertEqual(receipt.ocr_status, Receipt.OCRStatus.PROCESSED)
        self.assertEqual(receipt.merchant_name, "JOE'S COFFEE SHOP")
        self.assertEqual(receipt.receipt_date, date(2026, 12, 16))
        self.assertEqual(receipt.extracted_total, Decimal("12.69"))
        self.assertEqual(receipt.raw_text, self.OCR_RESULT["raw_text"])
        self.assertFalse(receipt.is_confirmed)
        self.assertTrue(receipt.image.name.startswith("receipts/"))
        self.assertTrue(os.path.isfile(receipt.image.path))
        # Critical: OCR output is a draft and must not create an expense.
        self.assertEqual(Expense.objects.count(), 0)

    def test_scan_accepts_camel_case_group_and_receipt_image_aliases(self):
        response = self.scan(user=self.member, group_key="groupId")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["group"], self.group.id)

        self.auth(self.member)
        with mock.patch(
            "apps.receipts.ocr_service.run_receipt_ocr", return_value=self.OCR_RESULT
        ):
            response = self.client.post(
                SCAN_URL,
                {"group": self.group.id, "receiptImage": make_image_file()},
                format="multipart",
            )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)

    def test_scan_accepts_png_and_jpeg_images(self):
        for name, content_type, fmt in (
            ("receipt.png", "image/png", "PNG"),
            ("receipt.jpg", "image/jpeg", "JPEG"),
        ):
            with self.subTest(name=name):
                image = make_image_file(
                    name=name, content_type=content_type, image_format=fmt
                )
                response = self.scan(user=self.member, image=image)
                self.assertEqual(
                    response.status_code, status.HTTP_201_CREATED, response.data
                )
        self.assertEqual(Receipt.objects.count(), 2)

    def test_scan_returns_unexpected_failure_status_gracefully(self):
        with self.assertLogs("apps.receipts.services", level="ERROR"):
            response = self.scan(
                user=self.member, ocr_result={}, ocr_exception=RuntimeError("boom")
            )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["ocr_status"], "failed")
        self.assertIn("Unexpected OCR error", response.data["ocr_error"])
        receipt = Receipt.objects.get(pk=response.data["id"])
        self.assertEqual(receipt.ocr_status, Receipt.OCRStatus.FAILED)
        self.assertTrue(os.path.isfile(receipt.image.path))

    def test_scan_handles_missing_tesseract_binary_gracefully(self):
        # Exercises the real OCR service path with Tesseract unavailable.
        self.auth(self.member)
        with mock.patch.object(
            ocr_service.pytesseract,
            "image_to_string",
            side_effect=pytesseract.TesseractNotFoundError(),
        ):
            response = self.client.post(
                SCAN_URL,
                {"group": self.group.id, "image": make_image_file()},
                format="multipart",
            )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["ocr_status"], "failed")
        self.assertIn("Tesseract OCR engine is not installed", response.data["ocr_error"])
        self.assertEqual(response.data["merchant_name"], "")
        self.assertIsNone(response.data["extracted_total"])
        self.assertFalse(response.data["is_confirmed"])

    def test_scan_handles_tesseract_runtime_error_gracefully(self):
        self.auth(self.member)
        with mock.patch.object(
            ocr_service.pytesseract,
            "image_to_string",
            side_effect=pytesseract.TesseractError(1, "bad engine state"),
        ):
            response = self.client.post(
                SCAN_URL,
                {"group": self.group.id, "image": make_image_file()},
                format="multipart",
            )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["ocr_status"], "failed")
        self.assertIn("Tesseract OCR failed", response.data["ocr_error"])

    def test_scan_sanitises_untrusted_ocr_values(self):
        dirty_result = {
            "raw_text": "garbage",
            "merchant_name": "  Shop   Name  " + ("x" * 300),
            "receipt_date": "not-a-date",
            "extracted_total": "-5.00",
        }
        response = self.scan(user=self.member, ocr_result=dirty_result)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["ocr_status"], "processed")
        self.assertTrue(response.data["merchant_name"].startswith("Shop Name"))
        self.assertEqual(len(response.data["merchant_name"]), 200)
        self.assertIsNone(response.data["receipt_date"])
        self.assertIsNone(response.data["extracted_total"])

    def test_scan_rounds_extracted_total_to_two_decimals(self):
        result = dict(self.OCR_RESULT, extracted_total="12.345")
        response = self.scan(user=self.member, ocr_result=result)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["extracted_total"], "12.35")

    def test_scan_garbage_total_from_real_parser_is_dropped(self):
        result = dict(self.OCR_RESULT, extracted_total="not-a-number")
        response = self.scan(user=self.member, ocr_result=result)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["ocr_status"], "processed")
        self.assertIsNone(response.data["extracted_total"])

    def test_non_member_cannot_scan_or_store_receipt(self):
        for user in (self.outsider, self.removed):
            with self.subTest(user=user.email):
                response = self.scan(user=user)
                self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
                self.assertIn("active member", response.data["detail"])
        self.assertEqual(Receipt.objects.count(), 0)
        receipts_dir = os.path.join(self._media_dir.name, "receipts")
        self.assertFalse(os.path.isdir(receipts_dir) and os.listdir(receipts_dir))

    def test_scan_rejects_unsupported_content_type(self):
        image = SimpleUploadedFile("note.txt", b"hello world", content_type="text/plain")
        response = self.scan(image=image)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("image", response.data)
        self.assertEqual(Receipt.objects.count(), 0)

    def test_scan_rejects_disallowed_image_type(self):
        image = make_image_file(name="anim.gif", content_type="image/gif", image_format="GIF")
        response = self.scan(image=image)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("image", response.data)
        self.assertEqual(Receipt.objects.count(), 0)

    def test_scan_rejects_fake_image_content(self):
        image = SimpleUploadedFile(
            "fake.png", b"this is not really a png file", content_type="image/png"
        )
        response = self.scan(image=image)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("image", response.data)
        self.assertEqual(Receipt.objects.count(), 0)

    def test_scan_rejects_empty_file(self):
        image = SimpleUploadedFile("empty.png", b"", content_type="image/png")
        response = self.scan(image=image)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("image", response.data)
        self.assertEqual(Receipt.objects.count(), 0)

    def test_scan_rejects_oversized_image(self):
        image = make_image_file(padding_bytes=4000)
        with self.settings(MAX_RECEIPT_IMAGE_SIZE=1024):
            response = self.scan(image=image)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("image", response.data)
        self.assertIn("MB or smaller", str(response.data["image"]))
        self.assertEqual(Receipt.objects.count(), 0)

    def test_scan_requires_image_and_group(self):
        self.auth(self.member)
        response = self.client.post(
            SCAN_URL, {"group": self.group.id}, format="multipart"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("image", response.data)

        response = self.client.post(
            SCAN_URL, {"image": make_image_file()}, format="multipart"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("group", response.data)

        response = self.client.post(
            SCAN_URL, {"group": 999999, "image": make_image_file()}, format="multipart"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("group", response.data)
        self.assertEqual(Receipt.objects.count(), 0)


class ReceiptReadAPITests(ReceiptAPITestBase):
    def setUp(self):
        super().setUp()
        self.receipt = self.make_receipt(
            uploader=self.member,
            merchant_name="Cafe",
            extracted_total=Decimal("12.69"),
            ocr_status=Receipt.OCRStatus.PROCESSED,
            raw_text="Cafe\nTOTAL 12.69",
        )
        self.other_receipt = self.make_receipt(
            uploader=self.outsider,
            group=self.other_group,
            merchant_name="Office Shop",
            extracted_total=Decimal("5.00"),
        )

    def test_receipt_endpoints_require_authentication(self):
        self.client.force_authenticate(user=None)
        self.assertEqual(self.client.get(RECEIPTS_URL).status_code, 401)
        self.assertEqual(self.client.get(detail_url(self.receipt.id)).status_code, 401)
        response = self.client.post(confirm_url(self.receipt.id), {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_list_returns_receipts_of_users_groups(self):
        self.auth(self.member2)
        response = self.client.get(RECEIPTS_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([row["id"] for row in response.data], [self.receipt.id])

        self.auth(self.outsider)
        response = self.client.get(RECEIPTS_URL)
        self.assertEqual([row["id"] for row in response.data], [self.other_receipt.id])

        self.auth(self.removed)
        response = self.client.get(RECEIPTS_URL)
        self.assertEqual(response.data, [])

    def test_list_filter_by_group(self):
        self.auth(self.member)
        response = self.client.get(RECEIPTS_URL, {"group": self.other_group.id})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])

        response = self.client.get(RECEIPTS_URL, {"groupId": self.group.id})
        self.assertEqual([row["id"] for row in response.data], [self.receipt.id])

        response = self.client.get(RECEIPTS_URL, {"group": "abc"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_detail_visible_to_group_members_only(self):
        self.auth(self.member2)
        response = self.client.get(detail_url(self.receipt.id))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], self.receipt.id)
        self.assertEqual(response.data["merchantName"], "Cafe")
        self.assertEqual(response.data["status"], "processed")
        self.assertEqual(
            response.data["imageUrl"],
            f"http://testserver/media/receipts/existing.png",
        )

        self.auth(self.outsider)
        self.assertEqual(
            self.client.get(detail_url(self.receipt.id)).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.auth(self.removed)
        self.assertEqual(
            self.client.get(detail_url(self.receipt.id)).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.auth(self.admin)
        self.assertEqual(
            self.client.get(detail_url(999999)).status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_linked_expense_id_is_exposed(self):
        expense = Expense.objects.create(
            group=self.group,
            title="Cafe",
            amount=Decimal("12.69"),
            currency="USD",
            paid_by=self.member,
            created_by=self.member,
            receipt=self.receipt,
        )
        self.auth(self.member)
        response = self.client.get(detail_url(self.receipt.id))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["expense_id"], expense.id)
        self.assertEqual(response.data["expenseId"], expense.id)

    def test_scan_put_and_delete_are_not_allowed(self):
        self.auth(self.member)
        self.assertEqual(
            self.client.put(detail_url(self.receipt.id), {}, format="json").status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        self.assertEqual(
            self.client.delete(detail_url(self.receipt.id)).status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        self.assertEqual(
            self.client.get(SCAN_URL).status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )


class ReceiptConfirmAPITests(ReceiptAPITestBase):
    def _receipt(self, **overrides):
        defaults = {
            "uploader": self.member,
            "merchant_name": "Cafe",
            "receipt_date": date(2026, 12, 16),
            "extracted_total": Decimal("12.69"),
            "ocr_status": Receipt.OCRStatus.PROCESSED,
            "raw_text": "Cafe\nTOTAL 12.69",
        }
        defaults.update(overrides)
        return self.make_receipt(**defaults)

    def test_confirm_with_corrected_values(self):
        receipt = self._receipt()
        self.auth(self.member)
        response = self.client.post(
            confirm_url(receipt.id),
            {
                "merchantName": "  Corner   Store ",
                "date": "2026-12-01",
                "total": "14.50",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        data = response.data
        self.assertEqual(data["merchant_name"], "Corner Store")
        self.assertEqual(data["merchantName"], "Corner Store")
        self.assertEqual(data["receipt_date"], "2026-12-01")
        self.assertEqual(data["extracted_total"], "14.50")
        self.assertEqual(data["total"], "14.50")
        self.assertTrue(data["is_confirmed"])
        self.assertTrue(data["isConfirmed"])
        self.assertFalse(data["needs_review"])
        self.assertIsNotNone(data["confirmed_at"])
        self.assertEqual(data["ocr_status"], "processed")

        receipt.refresh_from_db()
        self.assertTrue(receipt.is_confirmed)
        self.assertIsNotNone(receipt.confirmed_at)
        self.assertEqual(receipt.merchant_name, "Corner Store")
        self.assertEqual(receipt.receipt_date, date(2026, 12, 1))
        self.assertEqual(receipt.extracted_total, Decimal("14.50"))
        # Confirmation never creates an expense.
        self.assertEqual(Expense.objects.count(), 0)

    def test_confirm_accepts_snake_case_fields(self):
        receipt = self._receipt()
        self.auth(self.member)
        response = self.client.post(
            confirm_url(receipt.id),
            {
                "merchant_name": "Snake Store",
                "receipt_date": "2026-11-30",
                "extracted_total": "9.99",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["merchantName"], "Snake Store")
        self.assertEqual(response.data["extractedTotal"], "9.99")
        self.assertTrue(response.data["isConfirmed"])

    def test_confirm_with_empty_body_uses_extracted_values(self):
        receipt = self._receipt()
        self.auth(self.member2)
        response = self.client.post(confirm_url(receipt.id), {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["merchantName"], "Cafe")
        self.assertEqual(response.data["total"], "12.69")
        self.assertEqual(response.data["receiptDate"], "2026-12-16")
        self.assertTrue(response.data["isConfirmed"])

    def test_confirm_only_updates_supplied_fields(self):
        receipt = self._receipt()
        self.auth(self.member)
        response = self.client.post(
            confirm_url(receipt.id), {"merchant": "Renamed"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["merchantName"], "Renamed")
        self.assertEqual(response.data["total"], "12.69")
        self.assertEqual(response.data["receiptDate"], "2026-12-16")

    def test_confirm_requires_positive_total(self):
        receipt = self._receipt(extracted_total=None)
        self.auth(self.member)
        response = self.client.post(confirm_url(receipt.id), {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("extracted_total", response.data)
        receipt.refresh_from_db()
        self.assertFalse(receipt.is_confirmed)

        response = self.client.post(
            confirm_url(receipt.id), {"total": "0"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("extracted_total", response.data)

        response = self.client.post(
            confirm_url(receipt.id), {"total": "9.99"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertTrue(response.data["isConfirmed"])

    def test_confirm_rejects_negative_total_and_invalid_date(self):
        receipt = self._receipt()
        self.auth(self.member)
        response = self.client.post(
            confirm_url(receipt.id), {"total": "-1.00"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("extracted_total", response.data)
        response = self.client.post(
            confirm_url(receipt.id), {"date": "16-12-2026"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("receipt_date", response.data)
        receipt.refresh_from_db()
        self.assertFalse(receipt.is_confirmed)

    def test_confirm_after_failed_ocr_allows_manual_correction(self):
        receipt = self._receipt(
            merchant_name="",
            receipt_date=None,
            extracted_total=None,
            ocr_status=Receipt.OCRStatus.FAILED,
            raw_text="",
        )
        self.auth(self.member)
        response = self.client.post(
            confirm_url(receipt.id),
            {"merchantName": "Manual Store", "date": "2026-12-05", "total": "21.00"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertTrue(response.data["isConfirmed"])
        self.assertEqual(response.data["merchantName"], "Manual Store")
        self.assertEqual(response.data["total"], "21.00")

    def test_confirming_twice_updates_values(self):
        receipt = self._receipt()
        self.auth(self.member)
        first = self.client.post(confirm_url(receipt.id), {"total": "10.00"}, format="json")
        self.assertEqual(first.status_code, status.HTTP_200_OK, first.data)
        second = self.client.post(confirm_url(receipt.id), {"total": "11.00"}, format="json")
        self.assertEqual(second.status_code, status.HTTP_200_OK, second.data)
        self.assertEqual(second.data["total"], "11.00")
        self.assertEqual(Expense.objects.count(), 0)

    def test_non_member_cannot_confirm_or_see_receipt(self):
        receipt = self._receipt()
        for user in (self.outsider, self.removed):
            with self.subTest(user=user.email):
                self.auth(user)
                response = self.client.post(
                    confirm_url(receipt.id), {"total": "99.00"}, format="json"
                )
                self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        receipt.refresh_from_db()
        self.assertFalse(receipt.is_confirmed)
        self.assertEqual(receipt.extracted_total, Decimal("12.69"))

    def test_confirmed_receipt_can_then_be_used_in_expense(self):
        receipt = self._receipt()
        self.auth(self.member)
        confirm = self.client.post(
            confirm_url(receipt.id), {"total": "12.69"}, format="json"
        )
        self.assertEqual(confirm.status_code, status.HTTP_200_OK, confirm.data)
        self.assertEqual(Expense.objects.count(), 0)

        response = self.client.post(
            "/api/expenses/",
            {
                "groupId": self.group.id,
                "title": "Cafe",
                "amount": "12.69",
                "splitType": "equal",
                "splits": [{"userId": self.admin.id}, {"userId": self.member.id}],
                "receiptId": receipt.id,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["receiptId"], receipt.id)
        self.assertEqual(Expense.objects.count(), 1)


class ReceiptModelTests(ReceiptAPITestBase):
    def test_defaults_and_str(self):
        receipt = Receipt.objects.create(
            uploaded_by=self.member,
            group=self.group,
            image="receipts/default.png",
        )
        self.assertEqual(receipt.ocr_status, Receipt.OCRStatus.PENDING)
        self.assertEqual(receipt.merchant_name, "")
        self.assertEqual(receipt.raw_text, "")
        self.assertIsNone(receipt.receipt_date)
        self.assertIsNone(receipt.extracted_total)
        self.assertFalse(receipt.is_confirmed)
        self.assertIsNotNone(receipt.created_at)
        self.assertIn("Receipt", str(receipt))
        self.assertEqual(receipt.image.name, "receipts/default.png")

    def test_receipt_image_upload_path_uses_receipts_folder(self):
        image = make_image_file(name="my_receipt.png")
        receipt = Receipt.objects.create(
            uploaded_by=self.member,
            group=self.group,
            image=image,
            ocr_status=Receipt.OCRStatus.PENDING,
        )
        self.assertTrue(receipt.image.name.startswith("receipts/"))
        self.assertTrue(os.path.isfile(receipt.image.path))

    def test_database_rejects_invalid_ocr_status(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Receipt.objects.create(
                    uploaded_by=self.member,
                    group=self.group,
                    image="receipts/bad.png",
                    ocr_status="unknown",
                )

    def test_database_rejects_non_positive_extracted_total(self):
        for total in (Decimal("0.00"), Decimal("-1.00")):
            with self.subTest(total=total):
                with self.assertRaises(IntegrityError):
                    with transaction.atomic():
                        Receipt.objects.create(
                            uploaded_by=self.member,
                            group=self.group,
                            image="receipts/bad.png",
                            extracted_total=total,
                        )
