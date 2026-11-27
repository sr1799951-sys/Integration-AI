"""End-to-end tests for the Flask API to KavachEngine integration."""

from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest

from app import create_app
from app.extensions import db
from app.models import Complaint, ExtractedIdentifier, Transaction
from ai_engine.integration.backend_transaction_adapter import parse_transaction_endpoint
from ai_engine.schemas.input_schema import InputValidationError


@pytest.fixture
def app():
    application = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
    })
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def _add_identifier(complaint_id, value):
    return ExtractedIdentifier(
        complaint_id=complaint_id,
        identifier_type="UPI",
        normalized_value=value,
        masked_value="masked",
        identifier_hash=("a" if value.startswith("start-a") else "b") * 64,
    )


def test_transaction_adapter_parses_canonical_endpoints():
    assert parse_transaction_endpoint(
        "UPI: Sender@SampleUPI ", "source"
    ) == {"type": "UPI", "id": "Sender@SampleUPI"}
    assert parse_transaction_endpoint(
        "BANK:123456789", "source"
    ) == {"type": "BANK_ACCOUNT", "id": "123456789"}


@pytest.mark.parametrize("bad_value", ["", "UPI", "UPI:", "OTHER:id", None])
def test_transaction_adapter_rejects_invalid_endpoints(bad_value):
    with pytest.raises(InputValidationError):
        parse_transaction_endpoint(bad_value, "source")


def test_ai_endpoint_analyzes_saved_complaints_and_transaction_paths(client, app):
    base_time = datetime(2026, 11, 27, 10, 0, 0)

    with app.app_context():
        complaint_a = Complaint(
            complaint_ref="AI-E2E-001", incident_date=date(2026, 11, 27),
            description="Synthetic complaint A", amount_lost=Decimal("500.00")
        )
        complaint_b = Complaint(
            complaint_ref="AI-E2E-002", incident_date=date(2026, 11, 27),
            description="Synthetic complaint B", amount_lost=Decimal("750.00")
        )
        db.session.add_all([complaint_a, complaint_b])
        db.session.flush()
        db.session.add_all([
            _add_identifier(complaint_a.id, "start-a@sampleupi"),
            _add_identifier(complaint_b.id, "start-b@sampleupi"),
        ])

        rows = [
            ("TX-E2E-001", "UPI:start-a@sampleupi", "UPI:relay-a@sampleupi"),
            ("TX-E2E-002", "UPI:relay-a@sampleupi", "UPI:shared-sink@sampleupi"),
            ("TX-E2E-003", "UPI:start-b@sampleupi", "UPI:relay-b@sampleupi"),
            ("TX-E2E-004", "UPI:relay-b@sampleupi", "UPI:shared-sink@sampleupi"),
        ]
        db.session.add_all([
            Transaction(
                transaction_ref=ref, source=source, destination=destination,
                amount=Decimal("100.00"),
                timestamp=base_time + timedelta(minutes=index),
            )
            for index, (ref, source, destination) in enumerate(rows)
        ])
        db.session.commit()

    response = client.post("/api/ai/analyze")
    assert response.status_code == 200, response.get_json()
    payload = response.get_json()
    summary = payload["result"]["summary"]
    assert summary["complaints_analyzed"] == 2
    assert summary["transactions_analyzed"] == 4
    assert summary["ghost_link_findings"] >= 1
    assert "human review" in payload["note"].lower()


def test_transaction_api_records_are_consumed_by_ai_endpoint(client):
    tx_payload = {
        "transaction_ref": "TX-API-E2E-001",
        "source": "UPI:api-sender@sampleupi",
        "destination": "UPI:api-receiver@sampleupi",
        "amount": 42.50,
        "timestamp": "2026-11-27T10:30:00",
    }
    created = client.post("/api/transactions", json=tx_payload)
    assert created.status_code == 201, created.get_json()

    analyzed = client.post("/api/ai/analyze")
    assert analyzed.status_code == 200, analyzed.get_json()
    assert analyzed.get_json()["result"]["summary"]["transactions_analyzed"] == 1


def test_complaint_api_extracts_and_refreshes_identifiers(client, app, monkeypatch):
    monkeypatch.setenv("KAVACH_HASH_KEY", "test-only-kavach-hash-secret")
    created = client.post("/api/complaints", json={
        "complaint_ref": "AI-COMPLAINT-API-001",
        "incident_date": "2026-11-27",
        "description": (
            "Synthetic report: caller 9876543210 asked me to pay "
            "scammer-one@sampleupi"
        ),
        "amount_lost": 250,
    })
    assert created.status_code == 201, created.get_json()
    assert created.get_json()["identifiers_extracted"] >= 2

    complaint_id = created.get_json()["complaint"]["id"]
    updated = client.put(f"/api/complaints/{complaint_id}", json={
        "description": (
            "Updated synthetic report: caller 9123456780 used "
            "scammer-two@sampleupi"
        )
    })
    assert updated.status_code == 200, updated.get_json()

    with app.app_context():
        identifiers = ExtractedIdentifier.query.filter_by(
            complaint_id=complaint_id
        ).all()
        values = {item.normalized_value for item in identifiers}
        assert "9876543210" not in values
        assert "9123456780" in values
        assert "scammer-two@sampleupi" in values

    analysis = client.post("/api/ai/analyze")
    assert analysis.status_code == 200, analysis.get_json()
    assert analysis.get_json()["result"]["summary"]["complaints_analyzed"] == 1


def test_transaction_api_rejects_bad_endpoint_before_saving(client):
    response = client.post("/api/transactions", json={
        "transaction_ref": "TX-BAD-ENDPOINT",
        "source": "UNSUPPORTED:sender",
        "destination": "UPI:receiver@sampleupi",
        "amount": 10,
        "timestamp": "2026-11-27T10:30:00",
    })
    assert response.status_code == 400
    assert response.get_json()["error"] == "Invalid transaction endpoint"
