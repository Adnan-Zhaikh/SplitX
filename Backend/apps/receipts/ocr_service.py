"""
OCR service for receipt images (Tesseract via ``pytesseract``).

The module is split into two layers:

* Image/text extraction - :func:`configure_tesseract`, :func:`preprocess_image`,
  :func:`extract_text` and :func:`run_receipt_ocr` talk to the Tesseract engine.
  On Windows the engine is not on ``PATH`` by default; set ``TESSERACT_CMD`` in
  ``backend/.env`` (for example
  ``TESSERACT_CMD=C:\\Program Files\\Tesseract-OCR\\tesseract.exe``) or install
  Tesseract with the UB Mannheim installer, after which the common install
  locations are detected automatically.
* Text parsing - :func:`parse_amount_token`, :func:`extract_total`,
  :func:`extract_receipt_date`, :func:`extract_merchant_name` and
  :func:`parse_receipt_text` are pure functions with no OCR dependency, so they
  are easy to test and reuse.

OCR output is always treated as untrusted draft data; nothing here writes to
the database or creates expenses.
"""

import logging
import os
import re
import shutil
import subprocess
import sys
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

import pytesseract
from django.conf import settings
from PIL import Image, ImageOps

logger = logging.getLogger(__name__)

MONEY_QUANTUM = Decimal("0.01")


class OcrError(Exception):
    """Base error for OCR failures that should not crash the API request."""


class OcrEngineUnavailable(OcrError):
    """Raised when the Tesseract binary cannot be found or executed."""


# ---------------------------------------------------------------------------
# Tesseract configuration
# ---------------------------------------------------------------------------

_WINDOWS_DEFAULT_PATHS = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    os.path.join(
        os.environ.get("LOCALAPPDATA", ""), "Programs", "Tesseract-OCR", "tesseract.exe"
    ),
    os.path.join(
        os.environ.get("LOCALAPPDATA", ""), "Tesseract-OCR", "tesseract.exe"
    ),
)


def configure_tesseract() -> str:
    """Resolve and configure the Tesseract executable path.

    Priority: ``settings.TESSERACT_CMD`` -> ``tesseract`` on ``PATH`` -> common
    Windows install directories.  Returns the command that will be used.
    """
    configured = (getattr(settings, "TESSERACT_CMD", "") or "").strip()
    if configured:
        pytesseract.pytesseract.tesseract_cmd = configured
        return configured

    found = shutil.which("tesseract")
    if found:
        pytesseract.pytesseract.tesseract_cmd = found
        return found

    if sys.platform.startswith("win"):
        for candidate in _WINDOWS_DEFAULT_PATHS:
            if candidate and os.path.isfile(candidate):
                pytesseract.pytesseract.tesseract_cmd = candidate
                return candidate

    return pytesseract.pytesseract.tesseract_cmd


def is_engine_available() -> bool:
    """Return ``True`` when the configured Tesseract command exists."""
    command = configure_tesseract()
    if not command:
        return False
    if os.path.isfile(command):
        return True
    return shutil.which(command) is not None


def _ocr_settings() -> dict:
    return {
        "language": getattr(settings, "RECEIPT_OCR_LANGUAGE", "eng") or "eng",
        "config": getattr(settings, "RECEIPT_OCR_CONFIG", "--psm 6") or "",
        "timeout": int(getattr(settings, "RECEIPT_OCR_TIMEOUT", 30) or 0),
    }


# ---------------------------------------------------------------------------
# Image extraction
# ---------------------------------------------------------------------------


def preprocess_image(image) -> Image.Image:
    """Prepare a receipt image for Tesseract.

    Accepts a path, a file-like object or a ``PIL.Image``.  Applies EXIF
    rotation, converts to grayscale, stretches contrast and resizes very small
    or very large images into a range where Tesseract performs well.
    """
    if isinstance(image, Image.Image):
        img = image
    else:
        img = Image.open(image)
    img = ImageOps.exif_transpose(img)
    if img.mode not in ("L", "RGB"):
        img = img.convert("RGB")
    gray = ImageOps.grayscale(img)
    gray = ImageOps.autocontrast(gray, cutoff=1)

    width, height = gray.size
    longest = max(width, height)
    if longest and longest < 1000:
        factor = min(1600 / longest, 2.5)
        gray = gray.resize(
            (max(1, int(width * factor)), max(1, int(height * factor))),
            Image.Resampling.LANCZOS,
        )
    elif longest > 4000:
        factor = 2500 / longest
        gray = gray.resize(
            (max(1, int(width * factor)), max(1, int(height * factor))),
            Image.Resampling.LANCZOS,
        )
    return gray


def extract_text(image) -> str:
    """Run Tesseract on ``image`` and return the raw recognised text."""
    configure_tesseract()
    options = _ocr_settings()
    try:
        prepared = preprocess_image(image)
        text = pytesseract.image_to_string(
            prepared,
            lang=options["language"],
            config=options["config"],
            timeout=options["timeout"],
        )
        return text or ""
    except pytesseract.TesseractNotFoundError as exc:
        raise OcrEngineUnavailable(
            "Tesseract OCR engine is not installed or TESSERACT_CMD is not configured."
        ) from exc
    except (pytesseract.TesseractError, RuntimeError, subprocess.TimeoutExpired) as exc:
        message = str(exc) or exc.__class__.__name__
        raise OcrError(f"Tesseract OCR failed: {message}") from exc
    except OSError as exc:
        raise OcrError(f"Could not read the receipt image: {exc}") from exc


# ---------------------------------------------------------------------------
# Parsing helpers (pure functions, no OCR engine required)
# ---------------------------------------------------------------------------

_CURRENCY_SYMBOLS = "$€£¥₹₩₪₫₱₦₺₴฿"
_CURRENCY_CODES = (
    "USD|EUR|GBP|INR|JPY|CAD|AUD|CHF|CNY|BRL|NGN|ZAR|KES|AED|SGD|Rs"
)
_NUMBER_PATTERN = r"(?:\d{1,3}(?:[ ,.]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?)"
_AMOUNT_RE = re.compile(
    r"(?P<cur>[" + _CURRENCY_SYMBOLS + r"]|(?:US|CA|AU|HK|NZ|S)?\$|\b(?:" + _CURRENCY_CODES + r")\b\.?)?"
    r"\s*(?P<num>" + _NUMBER_PATTERN + r")(?![\d.,])",
    re.IGNORECASE,
)

_TOTAL_KEYWORD_RE = re.compile(
    r"\b(?:grand\s*t[o0]t[a4]l|t[o0]t[a4]l(?:\s*(?:amount|due|payable|incl\.?|inc\.?))?|"
    r"am[o0]unt\s*due|balance\s*due|net\s*(?:t[o0]t[a4]l|am[o0]unt|payable))\b",
    re.IGNORECASE,
)
_TOTAL_EXCLUDE_RE = re.compile(
    r"\b(?:sub[\s\-]*t[o0]t[a4]l|t[o0]t[a4]l\s*(?:items?|qty|quantity|savings?|discount|"
    r"tax|weight|units?|pieces?|pcs|count|no\.?|number))\b",
    re.IGNORECASE,
)

_MONTHS = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

_NUMERIC_DATE_RE = re.compile(r"(?<!\d)(\d{1,4})[./\-](\d{1,2})[./\-](\d{2,4})(?!\d)")
_DAY_MONTH_YEAR_RE = re.compile(
    r"(?<!\d)(\d{1,2})(?:st|nd|rd|th)?[\s\-./,]+([A-Za-z]{3,9})\.?[\s\-./,]+(\d{2,4})(?!\d)",
    re.IGNORECASE,
)
_MONTH_DAY_YEAR_RE = re.compile(
    r"(?<![A-Za-z])([A-Za-z]{3,9})\.?[\s\-./]+(\d{1,2})(?:st|nd|rd|th)?,?[\s\-./]+(\d{2,4})(?!\d)",
    re.IGNORECASE,
)
_DATE_EXCLUDE_RE = re.compile(
    r"\b(?:expir(?:e|es|y|ation)|valid\s*(?:until|thru|through|to|till)|best\s*before|"
    r"return\s*(?:by|before)|use\s*by)\b",
    re.IGNORECASE,
)

_MERCHANT_SKIP_RE = re.compile(
    r"^(?:receipt|invoice|tax\s*invoice|sales\s*receipt|cash\s*receipt|credit\s*memo|"
    r"debit\s*memo|thank\s*you|thanks|welcome|customer\s*copy|merchant\s*copy|"
    r"duplicate|original|tel|phone|fax|mobile|email|e-mail|www\.|https?://|"
    r"date|time|table|server|cashier|order|check|bill|gstin|vat|abn|tin|"
    r"address|store\s*#|terminal|register|transaction|auth)\b",
    re.IGNORECASE,
)


def parse_amount_token(token: str):
    """Parse a receipt amount string into a 2-decimal ``Decimal`` (or ``None``).

    Handles US (``1,234.56``) and European (``1.234,56`` / ``12,50``) styles.
    """
    if token is None:
        return None
    text = str(token).strip()
    # Tolerate a leading currency symbol or code (e.g. "$12.69", "Rs 450.00").
    text = re.sub(r"^[" + _CURRENCY_SYMBOLS + r"]+\s*", "", text)
    text = re.sub(
        r"^(?:" + _CURRENCY_CODES + r")\b\.?\s*", "", text, flags=re.IGNORECASE
    )
    text = text.replace(" ", "")
    if not text:
        return None

    if "," in text and "." in text:
        if text.rfind(",") > text.rfind("."):
            # 1.234,56 -> comma is the decimal separator
            text = text.replace(".", "").replace(",", ".")
        else:
            # 1,234.56 -> dot is the decimal separator
            text = text.replace(",", "")
    elif "," in text:
        if re.fullmatch(r"\d{1,3}(?:,\d{3})+", text):
            text = text.replace(",", "")
        elif text.count(",") == 1 and len(text.split(",")[1]) <= 2:
            text = text.replace(",", ".")
        else:
            text = text.replace(",", "")
    elif "." in text:
        if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", text):
            # 1.234 or 1.234.567 -> dot used as a thousands separator
            text = text.replace(".", "")
        elif text.count(".") > 1:
            text = text.replace(".", "")

    try:
        value = Decimal(text)
    except (InvalidOperation, ValueError):
        return None
    if not value.is_finite() or value < 0:
        return None
    return value.quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)


def _amount_candidates(line: str) -> list[dict]:
    candidates = []
    for match in _AMOUNT_RE.finditer(line):
        value = parse_amount_token(match.group("num"))
        if value is None:
            continue
        raw_number = match.group("num")
        candidates.append(
            {
                "value": value,
                "has_currency": bool(match.group("cur")),
                "has_decimal": bool(re.search(r"[.,]\d{1,2}$", raw_number)),
                "position": match.start(),
            }
        )
    return candidates


def extract_total(text: str):
    """Extract the receipt grand total as a ``Decimal`` where possible.

    Lines mentioning totals are scanned top-to-bottom; subtotal lines and
    non-monetary "total items/qty/savings/tax" lines are ignored.  When a line
    contains several numbers, the last currency/decimal amount is used, which
    matches layouts such as ``TOTAL 3 ITEMS 24.50``.  The last valid total line
    wins because receipts usually print the grand total near the bottom.
    """
    if not text:
        return None
    totals = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if not _TOTAL_KEYWORD_RE.search(line):
            continue
        if _TOTAL_EXCLUDE_RE.search(line):
            continue
        amounts = _amount_candidates(line)
        if not amounts:
            continue
        preferred = [a for a in amounts if a["has_currency"] or a["has_decimal"]]
        chosen = (preferred or amounts)[-1]["value"]
        if chosen > 0:
            totals.append(chosen)
    return totals[-1] if totals else None


def _expand_year(raw_year: int) -> int:
    if raw_year >= 100:
        return raw_year
    return 2000 + raw_year if raw_year <= 68 else 1900 + raw_year


def _safe_date(year: int, month: int, day: int):
    try:
        parsed = date(year, month, day)
    except ValueError:
        return None
    if not (1990 <= parsed.year <= 2100):
        return None
    return parsed


def _parse_numeric_date(match, *, day_first: bool):
    first, second, third = (int(g) for g in match.groups())
    if len(match.group(1)) == 4 or first > 31:
        # YYYY-MM-DD (or YYYY-DD-MM when the middle value is clearly a day)
        year = first
        if second <= 12 and third <= 31:
            parsed = _safe_date(year, second, third)
            if parsed:
                return parsed
        if third <= 12 and second <= 31:
            return _safe_date(year, third, second)
        return None

    year = _expand_year(third)
    a, b = first, second
    if a > 12 and b <= 12:
        return _safe_date(year, b, a)  # DD/MM/YYYY
    if b > 12 and a <= 12:
        return _safe_date(year, a, b)  # MM/DD/YYYY
    if a <= 12 and b <= 12:
        if day_first:
            parsed = _safe_date(year, b, a)
            if parsed:
                return parsed
        parsed = _safe_date(year, a, b)
        if parsed:
            return parsed
        return _safe_date(year, b, a)
    # Both > 12: try day/month order anyway (will fail validation if invalid)
    if day_first:
        return _safe_date(year, b, a)
    return _safe_date(year, a, b)


def _parse_day_month_year(match):
    day = int(match.group(1))
    month = _MONTHS.get(match.group(2).lower())
    if month is None:
        return None
    return _safe_date(_expand_year(int(match.group(3))), month, day)


def _parse_month_day_year(match):
    month = _MONTHS.get(match.group(1).lower())
    if month is None:
        return None
    return _safe_date(_expand_year(int(match.group(3))), month, int(match.group(2)))


def extract_receipt_date(text: str, *, day_first=None):
    """Extract the first plausible receipt date from OCR text.

    Supports ``YYYY-MM-DD``, ``DD/MM/YYYY``, ``MM/DD/YYYY``, ``DD/MM/YY`` and
    month-name formats such as ``16 Dec 2026`` or ``Dec 16, 2026``.  Lines
    referring to expiry / return-by dates are skipped.  Ambiguous numeric dates
    (both parts <= 12) use ``day_first`` (setting ``RECEIPT_DATE_DAYFIRST``,
    default ``True``).
    """
    if not text:
        return None
    if day_first is None:
        day_first = bool(getattr(settings, "RECEIPT_DATE_DAYFIRST", True))

    candidates = []  # (position, date)
    for line_match in re.finditer(r"[^\r\n]+", text):
        line = line_match.group(0)
        if _DATE_EXCLUDE_RE.search(line):
            continue
        offset = line_match.start()
        for match in _NUMERIC_DATE_RE.finditer(line):
            parsed = _parse_numeric_date(match, day_first=day_first)
            if parsed is not None:
                candidates.append((offset + match.start(), parsed))
        for match in _DAY_MONTH_YEAR_RE.finditer(line):
            parsed = _parse_day_month_year(match)
            if parsed is not None:
                candidates.append((offset + match.start(), parsed))
        for match in _MONTH_DAY_YEAR_RE.finditer(line):
            parsed = _parse_month_day_year(match)
            if parsed is not None:
                candidates.append((offset + match.start(), parsed))

    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0])
    return candidates[0][1]


def extract_merchant_name(text: str) -> str:
    """Guess the merchant/store name from the first meaningful lines of text."""
    if not text:
        return ""
    for raw_line in text.splitlines()[:8]:
        line = re.sub(r"\s+", " ", raw_line).strip()
        if len(line) < 2:
            continue
        if _MERCHANT_SKIP_RE.match(line):
            continue
        if re.match(r"^\d+\s+[A-Za-z]", line):
            # Likely a street address such as "123 Main Street".
            continue
        letters = re.findall(r"[A-Za-z]", line)
        digits = re.findall(r"\d", line)
        if len(letters) < 2:
            continue
        if len(digits) > len(letters):
            continue
        if re.search(r"https?://|www\.|@", line, re.IGNORECASE):
            continue
        if _NUMERIC_DATE_RE.fullmatch(line.strip()):
            continue
        cleaned = line.strip(" -*#:|\t")
        if len(cleaned) < 2:
            continue
        # Drop a trailing isolated amount such as "JOE'S CAFE 12.50".
        cleaned = re.sub(r"\s+[$€£¥₹]?\d+[.,]\d{2}$", "", cleaned).strip()
        if len(cleaned) < 2:
            continue
        return cleaned[:200]
    return ""


def parse_receipt_text(raw_text: str, *, day_first=None) -> dict:
    """Extract ``merchant_name``, ``receipt_date`` and ``extracted_total``."""
    return {
        "merchant_name": extract_merchant_name(raw_text),
        "receipt_date": extract_receipt_date(raw_text, day_first=day_first),
        "extracted_total": extract_total(raw_text),
    }


def run_receipt_ocr(image, *, day_first=None) -> dict:
    """Run Tesseract on ``image`` and parse the recognised text.

    Returns ``{"raw_text", "merchant_name", "receipt_date", "extracted_total"}``.
    Raises :class:`OcrEngineUnavailable` / :class:`OcrError` on failures.
    """
    raw_text = extract_text(image)
    parsed = parse_receipt_text(raw_text, day_first=day_first)
    return {"raw_text": raw_text, **parsed}
