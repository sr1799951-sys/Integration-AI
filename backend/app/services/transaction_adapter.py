"""Compatibility re-export for the backend transaction adapter."""

from ai_engine.integration.backend_transaction_adapter import (
    parse_transaction_endpoint,
    transaction_to_engine_record,
)

__all__ = ["parse_transaction_endpoint", "transaction_to_engine_record"]
