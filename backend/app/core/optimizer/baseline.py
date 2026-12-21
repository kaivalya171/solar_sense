"""Baseline_Schedule and a brute-force reference optimum for small instances without a battery."""

from __future__ import annotations

import itertools
import math

from app.core.optimizer.milp import H24, PlanInput, baseline, feasible_starts, jobs_profile, tan_phi

__all__ = ["baseline", "brute_force"]


def brute_force(inp: PlanInput) -> float | None:
    """Minimum day cost over every combination of job starts (no battery). None if nothing fits under CD."""
    if inp.battery is not None:
        raise ValueError("brute force reference does not model a battery")
    options = [feasible_starts(j, inp.first_hour) for j in inp.jobs]
    tb = tan_phi(inp.base_power_factor)
    best: float | None = None
    for combo in itertools.product(*options):
        starts = {j.job_id: s for j, s in zip(inp.jobs, combo, strict=True)}
        jp, jq = jobs_profile(inp.jobs, starts)
        cost, ok = 0.0, True
        for h in H24:
            surplus = inp.pv_kwh[h] - inp.base_kwh[h] - jp[h]
            imp = max(-surplus, 0.0)
            exp = min(max(surplus, 0.0), inp.export_cap_kwh[h]) if math.isfinite(inp.export_cap_kwh[h]) \
                else max(surplus, 0.0)
            if imp + inp.base_kwh[h] * tb + jq[h] > inp.contract_demand_kva + 1e-9:
                ok = False
                break
            cost += imp * inp.import_rate[h] - exp * inp.export_rate[h]
        if ok and (best is None or cost < best):
            best = cost
    return best
