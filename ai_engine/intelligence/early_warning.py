
"""Early-warning detection based on daily complaint surges."""

from collections import Counter
from datetime import date, datetime, timedelta


def _parse_date(value: str) -> date:
    """Parse an ISO date or timestamp."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Complaint date must be a non-empty ISO string")

    try:
        return datetime.fromisoformat(
            value.strip().replace("Z", "+00:00")
        ).date()
    except ValueError as exc:
        raise ValueError(f"Invalid complaint date: {value}") from exc


def detect_daily_surge(
    complaints: list[dict],
    window_days: int = 7,
    surge_multiplier: float = 2.0,
    min_daily_complaints: int = 3,
) -> list[dict]:
    """
    Detect days with unusually high complaint volume.

    A day is flagged when:
    - It has at least min_daily_complaints.
    - Its count is at least surge_multiplier times
      the average count over the preceding window_days.

    The first window_days are used to establish history.
    """
    if window_days < 1:
        raise ValueError("window_days must be at least 1")

    if surge_multiplier <= 1:
        raise ValueError("surge_multiplier must be greater than 1")

    if min_daily_complaints < 1:
        raise ValueError("min_daily_complaints must be at least 1")

    if not complaints:
        return []

    daily_counts = Counter()

    for complaint in complaints:
        if "date" not in complaint:
            raise ValueError("Every complaint must contain a date")

        daily_counts[_parse_date(complaint["date"])] += 1

    first_day = min(daily_counts)
    last_day = max(daily_counts)

    findings = []
    current_day = first_day + timedelta(days=window_days)

    while current_day <= last_day:
        previous_counts = [
            daily_counts[current_day - timedelta(days=offset)]
            for offset in range(1, window_days + 1)
        ]

        baseline = sum(previous_counts) / window_days
        current_count = daily_counts[current_day]

        if (
            current_count >= min_daily_complaints
            and baseline > 0
            and current_count >= baseline * surge_multiplier
        ):
            findings.append({
                "date": current_day.isoformat(),
                "complaint_count": current_count,
                "baseline_daily_average": round(baseline, 2),
                "surge_ratio": round(current_count / baseline, 2),
                "window_days": window_days,
                "signal": "DAILY_COMPLAINT_SURGE",
                "disclaimer": (
                    "A complaint-volume surge is an early-warning "
                    "indicator, not proof of fraud."
                ),
            })

        current_day += timedelta(days=1)

    return findings
