"""Conversion helpers for API/database integration."""


def to_json_compatible(value):
    if isinstance(value, dict):
        return {str(key): to_json_compatible(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [to_json_compatible(item) for item in value]
    if hasattr(value, "item"):
        return value.item()
    return value
