"""Hourly_Check, Inject_Cloud and the scheduler tick (Requirements 10.5, 10.6, 10.9, 10.10).

The monitored day is the plan day (demo date + 1). The clock hour is the current Asia/Kolkata
hour unless the caller passes one (the demo controls do). The Monitor only creates Proposed
plans and alerts; it never approves anything (Requirement 10.4).
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date, datetime

from app.core.models import Alert, Job, Plan
from app.core.optimizer.milp import PlanInput, PlanResult, feasible_starts, jobs_profile, plan_day, tan_phi
from app.core.plans.notifier import Notifier, fmt_hour, job_lines
from app.core.plans.store import ForecastOverride, PlanDraft, PlanStore, new_alert_id

DEVIATION_THRESHOLD = 0.15
WARNING_FRACTION = 0.90


@dataclass
class CheckOutcome:
    site_id: str
    day: date
    now_hour: int
    checked: bool
    deviation: float = 0.0
    replan: Plan | None = None
    warnings: list[Alert] = field(default_factory=list)
    message: str = ""

    def to_json(self) -> dict:
        return {"site_id": self.site_id, "day": self.day.isoformat(), "now_hour": self.now_hour,
                "checked": self.checked, "deviation": self.deviation,
                "replan": self.replan.model_dump(mode="json") if self.replan else None,
                "warnings": [w.model_dump(mode="json") for w in self.warnings], "message": self.message}


def apply_overrides(pv: list[float], overrides: list[ForecastOverride]) -> list[float]:
    out = list(pv)
    for ov in overrides:
        for h in ov.hours:
            out[h] *= 1.0 - ov.fraction
    return out


def deviation(forecast: list[float], planned: list[float], after_hour: int) -> float:
    f = sum(forecast[after_hour + 1:])
    p = sum(planned[after_hour + 1:])
    return abs(f - p) / p if p > 0 else 0.0


def projected_kva(plan: Plan, jobs: list[Job], base_pf: float, pv: list[float]) -> list[float]:
    """Apparent power of the Approved schedule if solar follows `pv` (battery dispatch unchanged)."""
    h_ = plan.hourly
    starts = {j.job_id: plan.job_starts[j.job_id] for j in jobs if j.job_id in plan.job_starts}
    _, jq = jobs_profile([j for j in jobs if j.job_id in starts], starts)
    tb = tan_phi(base_pf)
    out = []
    for h in range(24):
        load = h_.base_kwh[h] + h_.jobs_kwh[h] + h_.charge_kwh[h] - h_.discharge_kwh[h]
        imp = max(load - pv[h], 0.0)
        out.append(math.hypot(imp, h_.base_kwh[h] * tb + jq[h]))
    return out


class Monitor:
    def __init__(self, store: PlanStore, notifier: Notifier, plan_day_fn: Callable[[], date],
                 forecast_fn: Callable[[str], list[float]], plan_input_fn: Callable[[str], PlanInput]):
        self.store = store
        self.notifier = notifier
        self.plan_day = plan_day_fn
        self.forecast = forecast_fn
        self.plan_input = plan_input_fn

    def hourly_check(self, site_id: str, now_hour: int, now: datetime) -> CheckOutcome:
        day = self.plan_day()
        approved = self.store.approved_for(site_id, day)
        if approved is None:
            return CheckOutcome(site_id, day, now_hour, False, message="No approved plan for this day.")
        if now_hour >= 23:
            return CheckOutcome(site_id, day, now_hour, False, message="No hours left to plan.")
        pv = apply_overrides(self.forecast(site_id), self.store.overrides_for(site_id, day))
        inp = self.plan_input(site_id)
        outcome = CheckOutcome(site_id, day, now_hour, True, deviation(pv, approved.hourly.pv_kwh, now_hour))
        outcome.warnings = self._warnings(approved, inp, pv, now_hour, now)
        if outcome.deviation > DEVIATION_THRESHOLD:
            outcome.replan = self._replan(approved, inp, pv, now_hour, now, outcome.deviation)
        outcome.message = self._summary(outcome)
        return outcome

    def inject_cloud(self, site_id: str, hours: list[int], fraction: float, now_hour: int,
                     now: datetime) -> CheckOutcome:
        if not 0 < fraction <= 1:
            raise ValueError("fraction must be in (0, 1]")
        if not hours or any(h < 0 or h > 23 for h in hours):
            raise ValueError("hours must be between 0 and 23")
        self.store.put_override(ForecastOverride(site_id=site_id, day=self.plan_day(), hours=sorted(set(hours)),
                                                 fraction=fraction, created_at=now))
        return self.hourly_check(site_id, now_hour, now)

    def run_all(self, now_hour: int, now: datetime) -> list[CheckOutcome]:
        return [self.hourly_check(s, now_hour, now) for s in self.store.active_sites(self.plan_day())]

    # -------------------------------------------------------------- internals
    def _warnings(self, approved: Plan, inp: PlanInput, pv: list[float], now_hour: int,
                  now: datetime) -> list[Alert]:
        kva = projected_kva(approved, inp.jobs, inp.base_power_factor, pv)
        limit = WARNING_FRACTION * inp.contract_demand_kva
        existing = {(a.hour, a.plan_id) for a in self.store.list_alerts(approved.site_id)
                    if a.kind == "penalty_warning"}
        out = []
        for h in range(now_hour + 1, 24):
            if kva[h] <= limit or (h, approved.plan_id) in existing:
                continue
            alert = Alert(alert_id=new_alert_id(), site_id=approved.site_id, kind="penalty_warning",
                          message=(f"Penalty risk at {fmt_hour(h)}: the approved plan would draw {kva[h]:.1f} kVA, "
                                   f"above 90% of the {inp.contract_demand_kva:.0f} kVA contract demand."),
                          hour=h, projected_kva=kva[h], plan_id=approved.plan_id, created_at=now)
            self.notifier.notify(alert, f"SolarSense penalty warning for {fmt_hour(h)}")
            out.append(alert)
        return out

    def _replan(self, approved: Plan, inp: PlanInput, pv: list[float], now_hour: int, now: datetime,
                dev: float) -> Plan | None:
        first = now_hour + 1
        fixed = {}
        for j in inp.jobs:
            s = approved.job_starts.get(j.job_id, j.usual_start)
            if s < first or not feasible_starts(j, first):
                fixed[j.job_id] = s
        soc0 = approved.hourly.soc_kwh[now_hour] if inp.battery else None
        result = plan_day(replace(inp, pv_kwh=pv, first_hour=first, fixed_starts=fixed, initial_soc_kwh=soc0,
                                  prior=approved.hourly))
        if not isinstance(result, PlanResult):
            return None
        latest = self.store.list_for(approved.site_id, approved.day)[-1]
        if latest.state == "Proposed" and latest.origin == "replan" and \
                [round(x, 3) for x in latest.hourly.pv_kwh] == [round(x, 3) for x in result.hourly.pv_kwh]:
            return latest  # same forecast as the open proposal: no duplicate
        direction = "below" if sum(pv[first:]) < sum(approved.hourly.pv_kwh[first:]) else "above"
        reason = f"Solar for the rest of the day is {dev:.0%} {direction} the approved plan."
        plan = self.store.create_proposed(PlanDraft(
            site_id=approved.site_id, day=approved.day, origin="replan", reason=reason, job_starts=result.job_starts,
            hourly=result.hourly, plan_cost_inr=result.plan_cost_inr, baseline_cost_inr=result.baseline_cost_inr),
            now)
        changes = [x for x in job_lines(plan.job_starts, inp.jobs)
                   if x not in job_lines(approved.job_starts, inp.jobs)]
        msg = reason + (" Proposed changes: " + "; ".join(changes) + "." if changes else " Start times unchanged.")
        msg += " Approve the new plan in SolarSense to apply it."
        self.notifier.notify(Alert(alert_id=new_alert_id(), site_id=plan.site_id, kind="replan", message=msg,
                                   plan_id=plan.plan_id, created_at=now), "SolarSense replan proposed")
        return plan

    @staticmethod
    def _summary(o: CheckOutcome) -> str:
        parts = [f"Forecast differs from the approved plan by {o.deviation:.0%} for the remaining hours."]
        if o.replan:
            parts.append(f"New plan {o.replan.plan_id} proposed.")
        if o.warnings:
            parts.append("Penalty warnings for " + ", ".join(fmt_hour(w.hour or 0) for w in o.warnings) + ".")
        return " ".join(parts)
