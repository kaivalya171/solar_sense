"""Compact, number-complete summaries of engine results for agents (everything an agent may quote)."""

from __future__ import annotations

from app.core.forecast.tomorrow import ForecastResult
from app.core.models import Job
from app.core.optimizer.milp import Infeasible, PlanResult


def fmt_hour(h: int) -> str:
    return f"{h % 24:02d}:00"


def jobs_summary(jobs: list[Job], starts: dict[str, int]) -> list[dict]:
    out = []
    for j in jobs:
        s = starts.get(j.job_id, j.usual_start)
        out.append({"job_id": j.job_id, "name": j.name, "kw": j.kw, "start": fmt_hour(s),
                    "end": fmt_hour(s + j.duration_h), "usual_start": fmt_hour(j.usual_start),
                    "allowed_window": f"{fmt_hour(j.window_start)}-{fmt_hour(j.window_end)}",
                    "energy_kwh": j.kw * j.duration_h})
    return out


def plan_summary(result: PlanResult | Infeasible) -> dict:
    if isinstance(result, Infeasible):
        return result.to_json()
    h = result.hourly
    peak_hour = max(range(24), key=lambda i: h.apparent_kva[i])
    return {
        "feasible": True, "day": result.day.isoformat(), "jobs": jobs_summary(result.jobs, result.job_starts),
        "plan_cost_inr": round(result.plan_cost_inr, 2), "usual_schedule_cost_inr": round(result.baseline_cost_inr, 2),
        "saving_vs_usual_inr": round(result.baseline_cost_inr - result.plan_cost_inr, 2),
        "peak_apparent_power_kva": round(h.apparent_kva[peak_hour], 2), "peak_hour": fmt_hour(peak_hour),
        "contract_demand_kva": result.contract_demand_kva,
        "headroom_kva": round(result.contract_demand_kva - h.apparent_kva[peak_hour], 2),
        "grid_import_kwh": round(sum(h.import_kwh), 2), "solar_kwh": round(sum(h.pv_kwh), 2),
        "battery_discharge_kwh": round(sum(h.discharge_kwh), 2),
        "battery_wear_cost_inr_per_kwh": None if result.wear_cost_inr_per_kwh is None
        else round(result.wear_cost_inr_per_kwh, 2),
        "energy_moved_into_solar_hours_kwh": round(result.shifted_energy_kwh, 2),
    }


def forecast_summary(f: ForecastResult) -> dict:
    total = sum(f.hourly_kwh)
    clean = sum(f.hourly_clean_kwh)
    peak = max(range(24), key=lambda i: f.hourly_kwh[i])
    return {"day": f.day.isoformat(), "source": f.source, "solar_kwh": round(total, 2),
            "solar_if_clean_kwh": round(clean, 2), "dust_loss_kwh": round(clean - total, 2),
            "dust_loss_pct": round(100 * (1 - total / clean), 1) if clean else 0.0,
            "best_solar_hour": fmt_hour(peak), "best_solar_hour_kwh": round(f.hourly_kwh[peak], 2),
            "hourly_kwh": [round(x, 2) for x in f.hourly_kwh]}


def cleaning_summary(f: ForecastResult) -> dict:
    return f.to_json()["cleaning"] | {"horizon_days": 14}
