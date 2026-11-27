
import os
import re
import hmac
import hashlib

from app.extensions import db
from app.models import ExtractedIdentifier
from app.services.identifier_extractor import extract_all_identifiers


def normalize_identifier(identifier_type, value):
    value = value.strip()

    if identifier_type == "PHONE":
        digits = re.sub(r"\D", "", value)

        if digits.startswith("91") and len(digits) == 12:
            digits = digits[2:]

        return digits

    if identifier_type == "UPI":
        return value.lower()

    if identifier_type == "BANK":
        return re.sub(r"\D", "", value)

    return value


def generate_hash(identifier_type, value, secret_key):
    message = f"{identifier_type}:{value}".encode("utf-8")

    return hmac.new(
        secret_key.encode("utf-8"),
        message,
        hashlib.sha256
    ).hexdigest()


def mask_identifier(identifier_type, value):
    if identifier_type == "PHONE":
        return "******" + value[-4:]

    if identifier_type == "BANK":
        return "********" + value[-4:]

    if identifier_type == "UPI":
        if "@" not in value:
            return "****"

        username, domain = value.split("@", 1)
        return username[:2] + "***@" + domain

    return "****"


def process_complaint_identifiers(complaint_id, description):

    secret_key = os.environ.get("KAVACH_HASH_KEY")

    if not secret_key:
        raise ValueError("KAVACH_HASH_KEY is not set")

    extracted = extract_all_identifiers(description)

    identifier_columns = {
        "PHONE": "phone_numbers",
        "UPI": "upi_ids",
        "BANK": "bank_accounts"
    }

    inserted_count = 0

    for identifier_type, column in identifier_columns.items():

        identifiers = extracted.get(column, [])

        for value in identifiers:

            normalized = normalize_identifier(
                identifier_type, value
            )

            if not normalized:
                continue

            identifier_hash = generate_hash(
                identifier_type, normalized, secret_key
            )

            masked_value = mask_identifier(
                identifier_type, normalized
            )

            existing = ExtractedIdentifier.query.filter_by(
                complaint_id=complaint_id,
                identifier_type=identifier_type,
                identifier_hash=identifier_hash
            ).first()

            if existing:
                continue

            identifier = ExtractedIdentifier(
                complaint_id=complaint_id,
                identifier_type=identifier_type,
                normalized_value=normalized,
                masked_value=masked_value,
                identifier_hash=identifier_hash
            )

            db.session.add(identifier)
            inserted_count += 1

    return inserted_count
