
"""Conservative identifier normalisation helpers."""


def normalise_identifier(value: str) -> str:
    """Trim whitespace and case-fold identifiers; do not guess missing digits."""
    return str(value).strip().casefold()


def normalise_complaints(complaints: list[dict]) -> list[dict]:
    """Normalize complaint identifiers without modifying input records."""

    cleaned = []

    identifier_fields = (
        "phone_numbers",
        "upi_ids",
        "bank_accounts",
        "device_ids",
    )

    for complaint in complaints:
        record = dict(complaint)

        for field in identifier_fields:
            values = record.get(field) or []

            record[field] = [
                normalise_identifier(value)
                for value in values
                if str(value).strip()
            ]

        cleaned.append(record)

    return cleaned
