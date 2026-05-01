from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional


def parse_time(value: str | None) -> Optional[datetime]:
    if not value:
        return None
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def minutes_between(left: str | None, right: str | None) -> Optional[float]:
    left_dt = parse_time(left)
    right_dt = parse_time(right)
    if not left_dt or not right_dt:
        return None
    return abs((right_dt - left_dt).total_seconds()) / 60


def is_within_minutes(value: str | None, anchor: str | None, minutes: int) -> bool:
    delta = minutes_between(value, anchor)
    return delta is not None and delta <= minutes


def sortable_time(value: str | None) -> str:
    dt = parse_time(value)
    if not dt:
        return "9999-12-31T23:59:59+00:00"
    return dt.isoformat()


def fmt_minutes(value: Optional[float]) -> str:
    if value is None:
        return "unknown"
    if value < 1:
        return "<1m"
    return f"{value:.0f}m"

