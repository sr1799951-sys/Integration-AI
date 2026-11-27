
"""Transparent weighted risk score from the project report."""

DEFAULT_WEIGHTS = {
    "shared_entity": 0.30,
    "common_sink": 0.25,
    "time_burst": 0.20,
    "message_similarity": 0.15,
    "growth": 0.10,
}


def calculate_risk(signals: dict, weights: dict | None = None) -> dict:
    """Calculate a weighted prototype risk score."""

    weights = weights or DEFAULT_WEIGHTS

    if set(weights) != set(DEFAULT_WEIGHTS):
        raise ValueError(
            "weights must contain exactly the five documented risk signals"
        )

    if any(
        not isinstance(value, (int, float)) or isinstance(value, bool)
        for value in weights.values()
    ):
        raise ValueError("risk weights must be numeric")

    if any(value < 0 for value in weights.values()):
        raise ValueError("risk weights cannot be negative")

    if abs(sum(weights.values()) - 1.0) > 1e-9:
        raise ValueError("risk weights must sum to 1.0")

    values = {}

    for name in DEFAULT_WEIGHTS:
        value = float(signals.get(name, 0.0))

        if not 0.0 <= value <= 1.0:
            raise ValueError(f"{name} must be between 0 and 1")

        values[name] = value

    # Round before applying thresholds to avoid floating-point
    # boundary errors such as 0.7000000000000001.
    score = round(
        sum(weights[name] * values[name] for name in DEFAULT_WEIGHTS),
        3,
    )

    if score < 0.4:
        level = "LOW"
    elif score <= 0.7:
        level = "MEDIUM"
    else:
        level = "HIGH"

    return {
        "risk_score": score,
        "risk_level": level,
    }
