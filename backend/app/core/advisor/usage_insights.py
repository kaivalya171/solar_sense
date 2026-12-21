"""Usage_Insights: why a bill or month is high, and which loads could shift (Requirement 11.3)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from app.core.advisor.what_if import WhatIfChanges, what_if
from app.core.billing.rules import RuleSelection
from app.core.optimizer.inputs import solar_hours
from app.core.reality.waterfall import rules_for

if TYPE_CHECKING:
    from app.services import Services

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]


def _peak_hours(rules: RuleSelection) -> set[int]:
    if rules.tod is None:
        return set()
    return {h for w in rules.tod.body if w.label == "peak" for h in range(24) if w.contains(h)}


def _slab_reached(rules: RuleSelection, units: float) -> str:
    for i, s in enumerate(rules.energy.body):
        if s.to_units is None or units <= s.to_units:
            upper = "and above" if s.to_units is None else f"to {s.to_units:g}"
            return f"slab {i + 1} ({s.from_units:g} {upper} units at ₹{s.rate_inr_per_kwh:g})"
    return "top slab"


def best_solar_start(job, solar: set[int]) -> int | None:
    options = [s for s in range(job.window_start, job.window_end - job.duration_h + 1)
               if all(h in solar for h in range(s, s + job.duration_h))]
    if not options:
        return None
    return options[len(options) // 2]


def usage_insights(svc: Services, site_id: str) -> dict:
    profile = svc.registry.confirmed_profile(site_id)
    rules = rules_for(profile)
    r = svc.reality(site_id, profile)
    load = r.flows.load
    peak = _peak_hours(rules)
    months = []
    for m in range(1, 13):
        mask = load.index.month == m
        month_load = load[mask]
        share = float(month_load[np.isin(month_load.index.hour, list(peak))].sum() / month_load.sum()) \
            if peak and month_load.sum() > 0 else 0.0
        bill = r.monthly[m - 1]
        months.append({"month": MONTHS[m - 1], "billed_units": profile.monthly_units[m - 1],
                       "bill_without_solar_inr": round(bill["bill_without_solar_inr"], 2),
                       "bill_with_solar_inr": round(bill["bill_with_solar_inr"], 2),
                       "peak_window_share_pct": round(100 * share, 1),
                       "slab_reached": _slab_reached(rules, profile.monthly_units[m - 1])})
    highest = max(months, key=lambda x: x["bill_with_solar_inr"])
    lowest = min(months, key=lambda x: x["bill_with_solar_inr"])
    solar = set(solar_hours(rules)) or set(range(10, 16))
    shiftable = []
    for j in profile.jobs:
        start = best_solar_start(j, solar)
        if start is None or start == j.usual_start:
            continue
        w = what_if(svc, site_id, WhatIfChanges(shift_jobs={j.job_id: start}))
        shiftable.append({"job_id": j.job_id, "name": j.name, "usual_start": f"{j.usual_start:02d}:00",
                          "suggested_start": f"{start:02d}:00",
                          "annual_saving_inr": round(-w.delta_annual_cost_inr, 2),
                          "energy_per_day_kwh": j.kw * j.duration_h})
    shiftable.sort(key=lambda x: -x["annual_saving_inr"])
    peak_window = (f"{min(peak):02d}:00-{max(peak) + 1:02d}:00" if peak else "none")
    return {"site_id": site_id, "months": months, "highest_bill_month": highest["month"],
            "highest_bill_inr": highest["bill_with_solar_inr"], "lowest_bill_month": lowest["month"],
            "lowest_bill_inr": lowest["bill_with_solar_inr"], "peak_window": peak_window,
            "annual_units": float(sum(profile.monthly_units)), "shiftable_jobs": shiftable}
