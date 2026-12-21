"""Cleaning advice reference rule (Requirements 7.2–7.4).

Day 1 is tomorrow. For each candidate day d in 1..7, recovered energy is the extra solar energy
over days d..d+13 if the panels are cleaned on day d, compared with not cleaning. Cleaning is
recommended on the earliest day whose recovered value exceeds the Cleaning_Cost.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

CANDIDATE_DAYS = 7
HORIZON_DAYS = 14


@dataclass(frozen=True)
class CleaningAdvice:
    no_cleaning: bool
    recommended_day: int | None  # 1 = tomorrow
    recovered_kwh: float
    recovered_value_inr: float
    cleaning_cost_inr: float
    max_value_inr: float
    values_inr: dict[int, float]


def recovered_kwh(baseline_daily: Sequence[float], cleaned_daily: Sequence[float], day: int,
                  horizon: int = HORIZON_DAYS) -> float:
    lo, hi = day - 1, day - 1 + horizon
    return float(sum(c - b for c, b in zip(cleaned_daily[lo:hi], baseline_daily[lo:hi], strict=True)))


def cleaning_advice(baseline_daily: Sequence[float], cleaned_daily: Mapping[int, Sequence[float]],
                    value_per_kwh: float, cleaning_cost: float) -> CleaningAdvice:
    recovered = {d: recovered_kwh(baseline_daily, cleaned_daily[d], d) for d in range(1, CANDIDATE_DAYS + 1)}
    values = {d: kwh * value_per_kwh for d, kwh in recovered.items()}
    for d in range(1, CANDIDATE_DAYS + 1):
        if values[d] > cleaning_cost:
            return CleaningAdvice(False, d, recovered[d], values[d], cleaning_cost, max(values.values()), values)
    best = max(values, key=values.get)
    return CleaningAdvice(True, None, recovered[best], values[best], cleaning_cost, values[best], values)


def cleaning_cost_inr(kwp: float, per_kwp: float, minimum: float) -> float:
    return max(kwp * per_kwp, minimum)
