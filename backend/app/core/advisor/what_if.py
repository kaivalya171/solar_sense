"""What_If: re-run savings and planning with changed inputs, without changing stored data (11.4, 11.5).

Annual cost and grid import come from the hour-by-hour Reality bills (PV-only operation). When a
battery is added or resized, its effect is estimated from the day-ahead Planner on the 15th of every
month, scaled by the days in that month.
"""

from __future__ import annotations

import calendar
import math
from datetime import date, datetime, time, timedelta
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, Field

from app.core.data.assumptions import get_register
from app.core.models import Battery, SiteProfile
from app.core.optimizer.milp import PlanResult, plan_day
from app.core.pv.yield_sim import simulate
from app.core.reality.waterfall import reality

if TYPE_CHECKING:
    from app.services import Services


class WhatIfChanges(BaseModel):
    pv_kwp: float | None = Field(default=None, gt=0, le=1000)
    battery_kwh: float | None = Field(default=None, ge=0, le=1000)
    shift_jobs: dict[str, int] | None = None  # job id -> new usual start hour
    metering_type: Literal["net", "gross", "net_billing"] | None = None
    cleaning_every_days: int | None = Field(default=None, ge=1, le=365)

    def describe(self) -> str:
        parts = []
        if self.pv_kwp is not None:
            parts.append(f"{self.pv_kwp:g} kWp of solar")
        if self.battery_kwh is not None:
            parts.append(f"a {self.battery_kwh:g} kWh battery" if self.battery_kwh else "no battery")
        if self.shift_jobs:
            parts.append("jobs moved: " + ", ".join(f"{k} to {v:02d}:00" for k, v in self.shift_jobs.items()))
        if self.metering_type:
            parts.append(f"{self.metering_type.replace('_', ' ')} metering")
        if self.cleaning_every_days:
            parts.append(f"cleaning every {self.cleaning_every_days} days")
        return "; ".join(parts) or "no change"


class WhatIfResult(BaseModel):
    description: str
    annual_cost_before_inr: float
    annual_cost_after_inr: float
    delta_annual_cost_inr: float
    annual_import_before_kwh: float
    annual_import_after_kwh: float
    delta_annual_import_kwh: float
    peak_kva_before: float
    peak_kva_after: float
    delta_peak_kva: float
    annual_solar_before_kwh: float
    annual_solar_after_kwh: float
    co2_change_t: float
    battery_wear_cost_inr_per_kwh: float | None = None
    notes: list[str] = []


def default_battery(kwh: float) -> Battery:
    reg = get_register()
    eta = math.sqrt(float(reg.value("battery_round_trip_efficiency")))
    return Battery(usable_kwh=kwh, max_power_kw=kwh / 2, soc_min_kwh=0.1 * kwh, soc_max_kwh=0.95 * kwh,
                   eta_charge=eta, eta_discharge=eta, pack_cost_inr=kwh * float(reg.value("battery_pack_cost_inr_per_kwh")),
                   cycle_life=int(reg.value("battery_cycle_life")), initial_soc_kwh=0.3 * kwh)


def apply_changes(profile: SiteProfile, ch: WhatIfChanges) -> SiteProfile:
    update: dict = {}
    if ch.pv_kwp is not None:
        update["pv"] = profile.pv.model_copy(update={"kwp": ch.pv_kwp})
    if ch.battery_kwh is not None:
        update["battery"] = default_battery(ch.battery_kwh) if ch.battery_kwh > 0 else None
    if ch.metering_type is not None:
        update["metering_type"] = ch.metering_type
    if ch.shift_jobs:
        jobs = []
        for j in profile.jobs:
            if j.job_id in ch.shift_jobs:
                s = int(ch.shift_jobs[j.job_id])
                if not (j.window_start <= s and s + j.duration_h <= j.window_end):
                    raise ValueError(f"{j.name} must run between {j.window_start}:00 and {j.window_end}:00")
                j = j.model_copy(update={"usual_start": s})
            jobs.append(j)
        unknown = set(ch.shift_jobs) - {j.job_id for j in profile.jobs}
        if unknown:
            raise ValueError(f"unknown jobs: {', '.join(sorted(unknown))}")
        update["jobs"] = jobs
    return profile.model_copy(update=update)


def _peak_kva(r, pf: float) -> float:
    return float(r.flows.imp.max() / pf)


def _battery_effect(svc: Services, site_id: str, profile: SiteProfile, year: int) -> tuple[float, float, float]:
    """(annual cost change, annual import change, peak kVA with battery) from 12 representative days."""
    no_bat = profile.model_copy(update={"battery": None})
    d_cost = d_imp = 0.0
    peak = 0.0
    for m in range(1, 13):
        day = date(year, m, 15)
        with_b = plan_day(svc.plan_input(site_id, profile, day=day))
        without = plan_day(svc.plan_input(site_id, no_bat, day=day))
        if not (isinstance(with_b, PlanResult) and isinstance(without, PlanResult)):
            continue
        n = calendar.monthrange(year, m)[1]
        d_cost += (with_b.plan_cost_inr - without.plan_cost_inr) * n
        d_imp += (sum(with_b.hourly.import_kwh) - sum(without.hourly.import_kwh)) * n
        peak = max(peak, max(with_b.hourly.apparent_kva))
    return d_cost, d_imp, peak


def what_if(svc: Services, site_id: str, changes: WhatIfChanges) -> WhatIfResult:
    before_p = svc.registry.confirmed_profile(site_id)
    after_p = apply_changes(before_p, changes)
    year_data = svc.registry.get_year(site_id)
    before = svc.reality(site_id, before_p)
    if changes.cleaning_every_days:
        start = datetime.combine(date(year_data.frame.index[0].year, 1, 1), time(8))
        hours = [start + timedelta(days=d) for d in range(0, 366, changes.cleaning_every_days)]
        y = simulate(year_data.frame, year_data.latitude, year_data.longitude, after_p.pv, hours)
        after = reality(after_p, year_data.frame.index, y)
    else:
        after = svc.reality(site_id, after_p)
    cost_before = sum(m["bill_with_solar_inr"] for m in before.monthly)
    cost_after = sum(m["bill_with_solar_inr"] for m in after.monthly)
    imp_before, imp_after = float(before.flows.imp.sum()), float(after.flows.imp.sum())
    peak_before = _peak_kva(before, before_p.base_power_factor)
    peak_after = _peak_kva(after, after_p.base_power_factor)
    notes = ["Annual figures use hour-by-hour bills for the stored 2024 weather year."]
    battery_changed = changes.battery_kwh is not None and after_p.battery is not None
    if battery_changed:
        d_cost, d_imp, peak_b = _battery_effect(svc, site_id, after_p, int(year_data.frame.index[0].year))
        cost_after += d_cost
        imp_after += d_imp
        peak_after = peak_b or peak_after
        notes.append("Battery effect estimated from the optimised plan on the 15th of each month, "
                     "including battery wear cost.")
    ef = float(get_register().value("grid_emission_factor_t_per_mwh"))
    net_before = float(before.flows.imp.sum() - before.flows.exp.sum())
    net_after = float(after.flows.imp.sum() - after.flows.exp.sum()) + (imp_after - float(after.flows.imp.sum()))
    return WhatIfResult(
        description=changes.describe(),
        annual_cost_before_inr=round(cost_before, 2), annual_cost_after_inr=round(cost_after, 2),
        delta_annual_cost_inr=round(cost_after - cost_before, 2),
        annual_import_before_kwh=round(imp_before, 1), annual_import_after_kwh=round(imp_after, 1),
        delta_annual_import_kwh=round(imp_after - imp_before, 1),
        peak_kva_before=round(peak_before, 2), peak_kva_after=round(peak_after, 2),
        delta_peak_kva=round(peak_after - peak_before, 2),
        annual_solar_before_kwh=round(float(before.flows.pv.sum()), 1),
        annual_solar_after_kwh=round(float(after.flows.pv.sum()), 1),
        co2_change_t=round((net_after - net_before) / 1000 * ef, 3),
        battery_wear_cost_inr_per_kwh=round(after_p.battery.wear_cost_inr_per_kwh, 2) if after_p.battery else None,
        notes=notes,
    )


__all__ = ["WhatIfChanges", "WhatIfResult", "what_if", "apply_changes", "default_battery"]
