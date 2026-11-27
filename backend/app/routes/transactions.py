
from flask import Blueprint, request, jsonify
from app.extensions import db
from app.models import Transaction
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from sqlalchemy.exc import IntegrityError
from ai_engine.integration.backend_transaction_adapter import parse_transaction_endpoint
from ai_engine.schemas.input_schema import InputValidationError


transactions_bp = Blueprint("transactions", __name__)


def serialize_transaction(transaction):
    return {
        "id": transaction.id,
        "transaction_ref": transaction.transaction_ref,
        "source": transaction.source,
        "destination": transaction.destination,
        "amount": str(transaction.amount),
        "timestamp": transaction.timestamp.isoformat(),
        "created_at": (
            transaction.created_at.isoformat()
            if transaction.created_at else None
        ),
    }


@transactions_bp.route("/api/transactions", methods=["POST"])
def create_transaction():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Request must contain valid JSON"
        }), 400

    transaction_ref = data.get("transaction_ref")
    source = data.get("source")
    destination = data.get("destination")
    timestamp_value = data.get("timestamp")

    if not isinstance(transaction_ref, str) or not transaction_ref.strip():
        return jsonify({
            "error": "Transaction reference is required"
        }), 400

    transaction_ref = transaction_ref.strip()
    if len(transaction_ref) > 50:
        return jsonify({
            "error": "Transaction reference cannot exceed 50 characters"
        }), 400

    if not isinstance(source, str) or not source.strip():
        return jsonify({
            "error": "Source identifier is required"
        }), 400

    if not isinstance(destination, str) or not destination.strip():
        return jsonify({
            "error": "Destination identifier is required"
        }), 400

    source = source.strip()
    destination = destination.strip()

    try:
        source_endpoint = parse_transaction_endpoint(source, "source")
        destination_endpoint = parse_transaction_endpoint(
            destination, "destination"
        )
    except InputValidationError as exc:
        return jsonify({
            "error": "Invalid transaction endpoint",
            "details": str(exc),
        }), 400

    source_key = (
        source_endpoint["type"], source_endpoint["id"].casefold()
    )
    destination_key = (
        destination_endpoint["type"], destination_endpoint["id"].casefold()
    )
    if source_key == destination_key:
        return jsonify({
            "error": "Source and destination cannot be identical"
        }), 400

    # Store one canonical type spelling, including the BANK legacy alias.
    source = f"{source_endpoint['type']}:{source_endpoint['id']}"
    destination = (
        f"{destination_endpoint['type']}:{destination_endpoint['id']}"
    )

    if not isinstance(timestamp_value, str):
        return jsonify({
            "error": "Timestamp must be an ISO 8601 string"
        }), 400

    try:
        timestamp = datetime.fromisoformat(
            timestamp_value.replace("Z", "+00:00")
        )
        # Store UTC-naive timestamps consistently for SQLite DateTime.
        if timestamp.tzinfo is not None:
            timestamp = timestamp.astimezone(timezone.utc).replace(tzinfo=None)
    except (ValueError, TypeError):
        return jsonify({
            "error": "Invalid timestamp; use ISO 8601 format"
        }), 400

    try:
        amount = Decimal(str(data.get("amount")))

        if not amount.is_finite() or amount < 0:
            raise InvalidOperation

    except (InvalidOperation, ValueError, TypeError):
        return jsonify({
            "error": "Amount must be a valid non-negative number"
        }), 400

    transaction = Transaction(
        transaction_ref=transaction_ref,
        source=source,
        destination=destination,
        amount=amount,
        timestamp=timestamp,
    )

    try:
        db.session.add(transaction)
        db.session.commit()

    except IntegrityError:
        db.session.rollback()
        return jsonify({
            "error": "Transaction reference already exists"
        }), 409

    except Exception:
        db.session.rollback()
        return jsonify({
            "error": "Failed to create transaction"
        }), 500

    return jsonify({
        "message": "Transaction created successfully",
        "transaction": serialize_transaction(transaction),
    }), 201


@transactions_bp.route("/api/transactions", methods=["GET"])
def get_transactions():
    transactions = (
        Transaction.query
        .order_by(Transaction.timestamp.asc(), Transaction.id.asc())
        .all()
    )

    return jsonify({
        "count": len(transactions),
        "transactions": [
            serialize_transaction(transaction)
            for transaction in transactions
        ],
    }), 200
