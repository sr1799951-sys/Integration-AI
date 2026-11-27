"""Unit tests for canonical transaction endpoint conversion."""

import pytest

from ai_engine.schemas.input_schema import InputValidationError
from ai_engine.integration.backend_transaction_adapter import parse_transaction_endpoint


def test_parses_typed_endpoint_and_legacy_bank_alias():
    assert parse_transaction_endpoint("UPI:Sender@SampleUPI", "source") == {
        "type": "UPI", "id": "Sender@SampleUPI"
    }
    assert parse_transaction_endpoint("BANK:123456789", "source") == {
        "type": "BANK_ACCOUNT", "id": "123456789"
    }


@pytest.mark.parametrize("value", ["", "UPI", "UPI:", "OTHER:id", None])
def test_rejects_malformed_endpoint(value):
    with pytest.raises(InputValidationError):
        parse_transaction_endpoint(value, "source")
