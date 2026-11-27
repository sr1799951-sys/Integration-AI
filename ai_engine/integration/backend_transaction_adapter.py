"""Translate backend transaction rows into KavachEngine input records."""

from datetime import datetime

from ai_engine.schemas.input_schema import InputValidationError

_SUPPORTED_TYPES = {"UPI", "BANK_ACCOUNT", "PHONE", "DEVICE"}


def parse_transaction_endpoint(value: str, field_name: str) -> dict:
    """Parse a canonical ``TYPE:identifier`` value into a typed endpoint.

    The backend stores endpoints as strings for its API/database contract; the
    engine consumes typed dictionaries. ``BANK`` is accepted as a legacy alias
    for ``BANK_ACCOUNT`` because the complaint identifier extractor uses it.
    """
    if not isinstance(value, str) or not value.strip():
        raise InputValidationError(f"{field_name} must be a non-empty string")

    entity_type, separator, identifier = value.strip().partition(":")
    entity_type = entity_type.strip().upper()
    identifier = identifier.strip()

    if not separator or not identifier:
        raise InputValidationError(
            f"{field_name} must use TYPE:identifier format"
        )

    if entity_type == "BANK":
        entity_type = "BANK_ACCOUNT"

    if entity_type not in _SUPPORTED_TYPES:
        raise InputValidationError(
            f"{field_name} type must be one of {sorted(_SUPPORTED_TYPES)}"
        )

    return {"type": entity_type, "id": identifier}


def transaction_to_engine_record(transaction) -> dict:
    """Convert a SQLAlchemy Transaction row to a validated engine shape."""
    timestamp = transaction.timestamp
    if not isinstance(timestamp, datetime):
        raise InputValidationError("transaction.timestamp must be a datetime")

    return {
        "transaction_id": str(transaction.transaction_ref),
        "source": parse_transaction_endpoint(
            transaction.source, "transaction.source"
        ),
        "destination": parse_transaction_endpoint(
            transaction.destination, "transaction.destination"
        ),
        "amount": float(transaction.amount),
        "timestamp": timestamp.isoformat(),
    }
