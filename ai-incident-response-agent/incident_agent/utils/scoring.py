from __future__ import annotations

from typing import Iterable


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def weighted_score(parts: Iterable[tuple[float, float]]) -> float:
    total_weight = 0.0
    total = 0.0
    for score, weight in parts:
        total += score * weight
        total_weight += weight
    if total_weight <= 0:
        return 0.0
    return clamp(total / total_weight)

