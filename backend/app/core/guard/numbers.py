"""Number_Guard: every number in an agent reply must come from that turn's tool results, the user's
message, or the allowed clock hours and calendar values (Requirements 12.2, 3.4).
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

REL_TOL = 0.005
# A number not glued to letters (so "PM2.5", "CO2", "v3" are skipped), with optional Indian or
# Western digit grouping and decimals.
_NUM = re.compile(r"(?<![A-Za-z_\d.])(-?\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|-?\d+(?:\.\d+)?)(?![A-Za-z_\d])")
_UNIT_SUFFIX = re.compile(r"^(?:\s?(?:%|kwh|kw|kva|kvar|kwp|mwh|t|h|hrs?|hours?|units?|days?|am|pm|°|x))", re.I)


def extract_numbers(text: str) -> list[float]:
    out = []
    for m in _NUM.finditer(text):
        raw = m.group(1).replace(",", "")
        out.append(float(raw))
    return out


def _numbers_in(value) -> Iterable[float]:
    if isinstance(value, bool) or value is None:
        return
    if isinstance(value, int | float):
        yield float(value)
    elif isinstance(value, str):
        stripped = value.strip()
        if stripped[:1] in "[{":
            try:
                yield from _numbers_in(json.loads(stripped))
                return
            except ValueError:
                pass
        yield from extract_numbers(value)
    elif isinstance(value, dict):
        for v in value.values():
            yield from _numbers_in(v)
    elif isinstance(value, list | tuple):
        for v in value:
            yield from _numbers_in(v)


def _variants(x: float) -> set[float]:
    vs = {x, round(x), round(x, 1), round(x, 2), abs(x), float(round(abs(x)))}
    if abs(x) <= 1.5:  # fractions shown as percentages
        vs |= {x * 100, round(x * 100), round(x * 100, 1), abs(x * 100), float(round(abs(x * 100)))}
    return {float(v) for v in vs}


@dataclass
class AllowedSet:
    values: list[float] = field(default_factory=list)

    def allows(self, x: float) -> bool:
        if float(x).is_integer() and (0 <= x <= 31 or 2020 <= x <= 2030):  # clock hours, days, years
            return True
        return any(abs(x - a) <= REL_TOL * max(abs(a), 1e-9) or x == a for a in self.values)


def allowed_numbers(tool_results: Sequence, user_message: str = "") -> AllowedSet:
    values: set[float] = set()
    for r in tool_results:
        for n in _numbers_in(r):
            values |= _variants(n)
    for n in extract_numbers(user_message):
        values |= _variants(n)
    return AllowedSet(sorted(values))


@dataclass(frozen=True)
class GuardResult:
    ok: bool
    offending: list[float]


def check(reply: str, allowed: AllowedSet) -> GuardResult:
    bad = [n for n in extract_numbers(reply) if not allowed.allows(n)]
    return GuardResult(not bad, bad)
