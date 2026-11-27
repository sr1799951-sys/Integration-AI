"""Data cleaning, validation, normalization, deduplication, and masking utilities."""

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import math
import re
from typing import Any, Dict, List, Optional, Tuple


ALLOWED_STATUSES = ("Pending", "Under Review", "Resolved")
STATUS_MAP = {status.lower(): status for status in ALLOWED_STATUSES}

# Positive & negative context patterns for bank account validation
POSITIVE_BANK_CONTEXT_RE = re.compile(
    r"\b(?:bank\s*a/?c|a/?c(?:\s*no\.?|\s*number)?|acc(?:ount)?(?:\s*no\.?|\s*number)?|"
    r"acct(?:\s*no\.?)?|savings\s*account|current\s*account|beneficiary(?:\s*account)?|"
    r"credited\s*to|deposited\s*(?:in|to)|transferred\s*to\s*(?:account|a/?c|bank)|"
    r"bank|sbi|hdfc|icici|axis|pnb|kotak|canara|bob|baroda|union\s*bank|indusind|federal|"
    r"neft|imps|rtgs|ifsc)\b",
    re.IGNORECASE,
)

NEGATIVE_BANK_CONTEXT_RE = re.compile(
    r"\b(?:utr(?:\s*no\.?|\s*number)?|txn(?:\s*id|\s*no\.?|\s*ref)?|"
    r"transaction(?:\s*id|\s*no\.?|\s*ref(?:erence)?)?|rrn(?:\s*no\.?)?|"
    r"ref(?:erence)?(?:\s*no\.?|\s*id|\s*number)?|order(?:\s*id|\s*no\.?)?|"
    r"invoice(?:\s*no\.?)?|ticket(?:\s*id|\s*no\.?)?|complaint(?:\s*ref|\s*id)?|"
    r"otp|m?pin|cvv|aadha?ar|pan|ifsc|card(?:\s*no\.?|\s*number)?|"
    r"debit\s*card|credit\s*card|atm\s*card|phone(?:\s*no\.?|\s*number)?|"
    r"mobile(?:\s*no\.?|\s*number)?|mob\.?|tel\.?|whatsapp|helpline|call(?:ed)?(?:\s*from)?|"
    r"rs\.?|inr|rupees|amount|imei)\b|₹",
    re.IGNORECASE,
)

UNICODE_DASHES_RE = re.compile(r"[\u2010-\u2015\u2212]")
WHITESPACE_RE = re.compile(r"\s+")


def is_missing(value: Any) -> bool:
    """Return True if value is None, NaN, or blank string."""
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    if isinstance(value, str) and not value.strip():
        return True
    # Handle pandas NA / NaT safely without importing pandas hard dependency
    if type(value).__name__ in ("NAType", "NaTType"):
        return True
    return False


def clean_text(text: Any) -> str:
    """Normalize unicode dashes and collapse excessive whitespace."""
    if is_missing(text):
        return ""
    cleaned = str(text)
    cleaned = UNICODE_DASHES_RE.sub("-", cleaned)
    cleaned = WHITESPACE_RE.sub(" ", cleaned).strip()
    return cleaned


def _parse_date_value(raw_date: Any) -> Tuple[Optional[date], Optional[str]]:
    """Parse incident date from ISO or common Indian formats."""
    if is_missing(raw_date):
        return None, None
    if isinstance(raw_date, datetime):
        return raw_date.date(), None
    if isinstance(raw_date, date):
        return raw_date, None

    text = clean_text(raw_date)
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt).date(), None
        except ValueError:
            continue
    return None, f"Invalid incident_date '{text}'; set to None"


def _parse_amount_value(raw_amount: Any) -> Tuple[Decimal, Optional[str]]:
    """Clean currency symbols/commas and parse non-negative Decimal."""
    if is_missing(raw_amount):
        return Decimal("0.00"), "Missing amount_lost; defaulted to 0.00"

    text = clean_text(raw_amount)
    text = re.sub(r"(?i)(?:rs\.?|inr|₹|/-|,)", "", text).strip()
    try:
        amount = Decimal(text)
        if not amount.is_finite() or amount < 0:
            raise InvalidOperation
        return amount.quantize(Decimal("0.01")), None
    except (InvalidOperation, ValueError):
        return Decimal("0.00"), f"Invalid amount_lost '{raw_amount}'; defaulted to 0.00"


def clean_complaint_record(record: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """Clean and validate an incoming complaint record without discarding it.

    Returns (cleaned_record, warnings).
    """
    warnings: List[str] = []

    raw_ref = record.get("complaint_ref")
    complaint_ref = clean_text(raw_ref)
    if not complaint_ref:
        warnings.append("Missing complaint_ref")

    raw_desc = record.get("description")
    if is_missing(raw_desc):
        description = ""
        warnings.append("Missing description")
    else:
        # Preserve original text wording while trimming outer whitespace
        description = str(raw_desc).strip()

    incident_date, date_warning = _parse_date_value(record.get("incident_date"))
    if date_warning:
        warnings.append(date_warning)

    amount_lost, amount_warning = _parse_amount_value(record.get("amount_lost"))
    if amount_warning:
        warnings.append(amount_warning)

    raw_status = record.get("status")
    if is_missing(raw_status):
        status = "Pending"
    else:
        normalized_status_key = clean_text(raw_status).lower()
        if normalized_status_key in STATUS_MAP:
            status = STATUS_MAP[normalized_status_key]
        else:
            status = "Pending"
            warnings.append(f"Invalid status '{raw_status}'; defaulted to Pending")

    cleaned = {
        "complaint_ref": complaint_ref,
        "incident_date": incident_date,
        "description": description,
        "amount_lost": amount_lost,
        "status": status,
    }
    return cleaned, warnings


def validate_phone_number(candidate: Any) -> Tuple[bool, Optional[str], Optional[str]]:
    """Validate and normalize an Indian mobile phone number.

    Returns (is_valid, normalized_e164, rejection_reason).
    """
    if is_missing(candidate):
        return False, None, "empty_phone"

    cleaned = clean_text(candidate)
    # Strip standard formatting characters
    compact = re.sub(r"[\s().-]", "", cleaned)

    if compact.startswith("+91"):
        core = compact[3:]
    elif compact.startswith("91") and len(compact) == 12:
        core = compact[2:]
    elif compact.startswith("0") and len(compact) == 11:
        core = compact[1:]
    else:
        core = compact

    if not core.isdigit():
        return False, None, "non_numeric_phone"
    if len(core) != 10:
        return False, None, "invalid_phone_length"
    if core[0] not in "6789":
        return False, None, "invalid_indian_mobile_prefix"
    if len(set(core)) == 1:
        return False, None, "repeated_digits_phone"

    return True, f"+91{core}", None


def normalize_phone_number(candidate: Any) -> Optional[str]:
    """Normalize a valid Indian phone number to +91XXXXXXXXXX, or None if invalid."""
    is_valid, normalized, _ = validate_phone_number(candidate)
    return normalized if is_valid else None


def validate_upi_id(candidate: Any) -> Tuple[bool, Optional[str], Optional[str]]:
    """Validate and normalize an Indian UPI VPA without altering its identity.

    Returns (is_valid, normalized_upi, rejection_reason).
    """
    if is_missing(candidate):
        return False, None, "empty_upi"

    cleaned = clean_text(candidate).strip(".,;:!?\"'()[]{}")
    if cleaned.count("@") != 1:
        return False, None, "invalid_upi_format"

    local_part, handle = cleaned.split("@", 1)
    local_norm = local_part.lower()
    handle_norm = handle.lower()

    if "." in handle_norm:
        return False, None, "email_domain_not_upi"
    if not re.fullmatch(r"[a-z]{2,30}", handle_norm):
        return False, None, "invalid_upi_handle"
    if not (2 <= len(local_norm) <= 64):
        return False, None, "invalid_upi_username_length"
    if ".." in local_norm:
        return False, None, "consecutive_dots_in_upi"
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9._-]{0,62}[a-z0-9])?", local_norm):
        return False, None, "invalid_upi_username"

    return True, f"{local_norm}@{handle_norm}", None


def normalize_upi_id(candidate: Any) -> Optional[str]:
    """Normalize a valid UPI ID (lowercased, trimmed) or return None if invalid."""
    is_valid, normalized, _ = validate_upi_id(candidate)
    return normalized if is_valid else None


def _last_match_end(pattern: re.Pattern, text: str) -> Optional[int]:
    """Return end index of the rightmost match in text, or None."""
    last_end = None
    for match in pattern.finditer(text):
        last_end = match.end()
    return last_end


def validate_bank_account(
    candidate: Any,
    context_before: str = "",
    context_after: str = "",
    require_context: bool = False,
) -> Tuple[bool, Optional[str], Optional[str]]:
    """Validate and normalize a bank account candidate using format and context rules.

    Returns (is_valid, normalized_digits, rejection_reason).
    """
    if is_missing(candidate):
        return False, None, "empty_account"

    cleaned = clean_text(candidate)
    if re.search(r"[xX*]", cleaned):
        return False, None, "masked_or_incomplete_account"

    compact = re.sub(r"[\s-]", "", cleaned)
    if not compact.isdigit():
        return False, None, "non_numeric_account"

    if not (9 <= len(compact) <= 18):
        return False, None, "invalid_account_length"

    if len(set(compact)) == 1:
        return False, None, "repeated_digits_account"

    # Evaluate context if context text was supplied or required
    if context_before or context_after or require_context:
        before_window = clean_text(context_before[-70:])
        after_window = clean_text(context_after[:30])

        pos_before_end = _last_match_end(POSITIVE_BANK_CONTEXT_RE, before_window)
        neg_before_end = _last_match_end(NEGATIVE_BANK_CONTEXT_RE, before_window)

        if neg_before_end is not None:
            # Negative keyword immediately precedes candidate (closer than any positive keyword)
            if pos_before_end is None or neg_before_end >= pos_before_end:
                return False, None, "negative_context_keyword"

        # Check immediate suffix (e.g., "45000/-" or "1234567890 (UTR)")
        if re.match(r"^(?:/-|rupees|inr)\b", after_window, re.IGNORECASE):
            return False, None, "currency_suffix_context"

        if require_context:
            has_positive = pos_before_end is not None or bool(
                POSITIVE_BANK_CONTEXT_RE.search(after_window)
            )
            if not has_positive:
                return False, None, "missing_bank_account_context"

    return True, compact, None


def normalize_bank_account(candidate: Any) -> Optional[str]:
    """Normalize a valid bank account number (digits only) or return None."""
    is_valid, normalized, _ = validate_bank_account(candidate, require_context=False)
    return normalized if is_valid else None


def deduplicate_identifiers(
    items: List[Dict[str, str]],
) -> List[Dict[str, str]]:
    """Remove duplicate (identifier_type, normalized_value) entries preserving order."""
    seen = set()
    unique_items: List[Dict[str, str]] = []
    for item in items:
        key = (item["identifier_type"], item["normalized_value"])
        if key not in seen:
            seen.add(key)
            unique_items.append(item)
    return unique_items


def mask_identifier(identifier_type: str, normalized_value: str) -> str:
    """Mask sensitive identifiers for safe API responses."""
    if not normalized_value:
        return ""

    if identifier_type == "phone":
        # +919876543210 -> +91******3210
        if normalized_value.startswith("+91") and len(normalized_value) == 13:
            return f"+91******{normalized_value[-4:]}"
        if len(normalized_value) > 4:
            return "*" * (len(normalized_value) - 4) + normalized_value[-4:]
        return "*" * len(normalized_value)

    if identifier_type == "upi":
        if "@" in normalized_value:
            local_part, handle = normalized_value.split("@", 1)
            if len(local_part) <= 2:
                masked_local = "*" * len(local_part)
            elif len(local_part) <= 4:
                masked_local = local_part[0] + ("*" * (len(local_part) - 1))
            else:
                masked_local = (
                    local_part[:2]
                    + ("*" * (len(local_part) - 4))
                    + local_part[-2:]
                )
            return f"{masked_local}@{handle}"
        return "*" * len(normalized_value)

    if identifier_type == "bank_account":
        if len(normalized_value) <= 4:
            return "*" * len(normalized_value)
        return ("*" * (len(normalized_value) - 4)) + normalized_value[-4:]

    return normalized_value
