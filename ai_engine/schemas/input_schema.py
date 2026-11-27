
"""Input validation for the Kavach-Net AI engine."""

from datetime import date, datetime
from math import isfinite
from typing import Any


class InputValidationError(ValueError):
    """Raised when input records are malformed."""


COMPLAINT_REQUIRED = ("complaint_id", "date")

IDENTIFIER_FIELDS = (
    "phone_numbers",
    "upi_ids",
    "bank_accounts",
    "device_ids",
)

TRANSACTION_REQUIRED = (
    "transaction_id",
    "source",
    "destination",
    "amount",
    "timestamp",
)

SUPPORTED_ENDPOINT_TYPES = {
    "UPI",
    "BANK_ACCOUNT",
    "PHONE",
    "DEVICE",
}


def _validate_non_empty_string(value: Any, field_name: str) -> None:
    """Validate that a field contains a non-empty string."""
    if not isinstance(value, str) or not value.strip():
        raise InputValidationError(
            f"{field_name} must be a non-empty string"
        )


def validate_endpoint(endpoint: Any, field_name: str) -> None:
    """Validate a typed transaction endpoint."""

    if not isinstance(endpoint, dict):
        raise InputValidationError(
            f"{field_name} must be an object containing type and id"
        )

    entity_type = endpoint.get("type")
    identifier = endpoint.get("id")

    if not isinstance(entity_type, str):
        raise InputValidationError(
            f"{field_name}.type must be a string"
        )

    if entity_type.strip().upper() not in SUPPORTED_ENDPOINT_TYPES:
        raise InputValidationError(
            f"{field_name}.type must be one of "
            f"{sorted(SUPPORTED_ENDPOINT_TYPES)}"
        )

    _validate_non_empty_string(
        identifier,
        f"{field_name}.id",
    )


def _validate_complaint_date(value: Any, field_name: str) -> None:
    """Validate an ISO-format calendar date."""

    _validate_non_empty_string(value, field_name)

    try:
        date.fromisoformat(value)
    except ValueError:
        raise InputValidationError(
            f"{field_name} must be a valid ISO date (YYYY-MM-DD)"
        ) from None


def _validate_timestamp(value: Any, field_name: str) -> None:
    """Validate an ISO-format transaction timestamp."""

    _validate_non_empty_string(value, field_name)

    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        raise InputValidationError(
            f"{field_name} must be a valid ISO timestamp"
        ) from None

    if "T" not in value and " " not in value:
        raise InputValidationError(
            f"{field_name} must include a time component"
        )

def _validate_amount(value: Any, field_name: str) -> None:
    """Validate a finite, non-negative transaction amount."""

    if isinstance(value, bool):
        raise InputValidationError(
            f"{field_name} must be numeric, not boolean"
        )

    try:
        amount = float(value)
    except (TypeError, ValueError, OverflowError):
        raise InputValidationError(
            f"{field_name} must be numeric"
        ) from None

    if not isfinite(amount):
        raise InputValidationError(
            f"{field_name} must be a finite number"
        )

    if amount < 0:
        raise InputValidationError(
            f"{field_name} cannot be negative"
        )


def validate_records(
    complaints: list[dict[str, Any]],
    transactions: list[dict[str, Any]],
) -> None:
    """Validate complaint and transaction input records."""

    if not isinstance(complaints, list):
        raise InputValidationError("complaints must be a list")

    if not isinstance(transactions, list):
        raise InputValidationError("transactions must be a list")

    seen_complaints = set()

    for index, record in enumerate(complaints):

        if not isinstance(record, dict):
            raise InputValidationError(
                f"complaints[{index}] must be a dictionary"
            )

        for field in COMPLAINT_REQUIRED:
            if field not in record:
                raise InputValidationError(
                    f"complaints[{index}] missing: {field}"
                )

        complaint_id = record["complaint_id"]

        _validate_non_empty_string(
            complaint_id,
            f"complaints[{index}].complaint_id",
        )

        _validate_complaint_date(
            record["date"],
            f"complaints[{index}].date",
        )

        if complaint_id in seen_complaints:
            raise InputValidationError(
                f"duplicate complaint_id: {complaint_id}"
            )

        seen_complaints.add(complaint_id)

        for field in IDENTIFIER_FIELDS:
            value = record.get(field, [])

            if value is None:
                continue

            if not isinstance(value, list) or not all(
                isinstance(item, str) and item.strip()
                for item in value
            ):
                raise InputValidationError(
                    f"complaints[{index}].{field} "
                    "must be a list of non-empty strings"
                )

    seen_transactions = set()

    for index, record in enumerate(transactions):

        if not isinstance(record, dict):
            raise InputValidationError(
                f"transactions[{index}] must be a dictionary"
            )

        for field in TRANSACTION_REQUIRED:
            if field not in record or record[field] is None:
                raise InputValidationError(
                    f"transactions[{index}] missing: {field}"
                )

        tx_id = record["transaction_id"]

        _validate_non_empty_string(
            tx_id,
            f"transactions[{index}].transaction_id",
        )

        if tx_id in seen_transactions:
            raise InputValidationError(
                f"duplicate transaction_id: {tx_id}"
            )

        seen_transactions.add(tx_id)

        source = record["source"]
        destination = record["destination"]

        validate_endpoint(
            source,
            f"transactions[{index}].source",
        )

        validate_endpoint(
            destination,
            f"transactions[{index}].destination",
        )

        source_key = (
            source["type"].strip().upper(),
            source["id"].strip().casefold(),
        )

        destination_key = (
            destination["type"].strip().upper(),
            destination["id"].strip().casefold(),
        )

        if source_key == destination_key:
            raise InputValidationError(
                f"transactions[{index}] source and destination "
                "cannot be identical"
            )

        _validate_amount(
            record["amount"],
            f"transactions[{index}].amount",
        )

        _validate_timestamp(
            record["timestamp"],
            f"transactions[{index}].timestamp",
        )
