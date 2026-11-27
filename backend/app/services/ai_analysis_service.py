"""Load backend complaint and transaction records for KavachEngine."""

from app.models import Complaint, Transaction
from ai_engine.integration.backend_transaction_adapter import transaction_to_engine_record
from app.services.ai_service import ai_service

_IDENTIFIER_FIELD_BY_TYPE = {
    "PHONE": "phone_numbers",
    "UPI": "upi_ids",
    "BANK": "bank_accounts",
    "BANK_ACCOUNT": "bank_accounts",
    "DEVICE": "device_ids",
}


def _complaint_to_engine_record(complaint):
    """Map one persisted complaint and its extracted identifiers to engine data."""
    record = {
        "complaint_id": str(complaint.complaint_ref),
        "date": (
            complaint.incident_date.isoformat()
            if complaint.incident_date
            else complaint.created_at.date().isoformat()
        ),
        "message": complaint.description or "",
        "amount": float(complaint.amount_lost or 0),
        "phone_numbers": [],
        "upi_ids": [],
        "bank_accounts": [],
        "device_ids": [],
    }

    for identifier in complaint.extracted_identifiers:
        field = _IDENTIFIER_FIELD_BY_TYPE.get(
            str(identifier.identifier_type).strip().upper()
        )
        if field and identifier.normalized_value:
            record[field].append(str(identifier.normalized_value))

    for field in (
        "phone_numbers", "upi_ids", "bank_accounts", "device_ids"
    ):
        record[field] = list(dict.fromkeys(record[field]))

    return record


def analyze_stored_complaints():
    """Analyze all stored complaints and transaction records."""
    complaints = Complaint.query.order_by(Complaint.id.asc()).all()
    transactions = (
        Transaction.query
        .order_by(Transaction.timestamp.asc(), Transaction.id.asc())
        .all()
    )

    engine_complaints = [
        _complaint_to_engine_record(complaint) for complaint in complaints
    ]
    engine_transactions = [
        transaction_to_engine_record(transaction) for transaction in transactions
    ]

    return ai_service.analyze(
        complaints=engine_complaints,
        transactions=engine_transactions,
    )
