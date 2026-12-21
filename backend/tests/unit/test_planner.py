import math
from dataclasses import replace
from datetime import date

import pytest

from app.config import get_settings
from app.core.data.profile_store import MemoryProfileStore
from app.core.data.sites import SiteRegistry
from app.core.models import Battery
from app.core.optimizer.milp import Infeasible, PlanInput, PlanResult, plan_day

SOLAR = frozenset(range(9, 17))


@pytest.fixture(scope="module")
def school():
    return SiteRegistry(get_settings().data_dir, MemoryProfileStore()).get_profile("ajmer_school")


def school_day(profile, **over) -> PlanInput:
    pv = [max(0.0, math.sin((h - 6) / 12 * math.pi)) * 24 for h in range(24)]
    base = [6 + (4 * math.sin((h - 6) / 12 * math.pi) if 7 < h < 17 else 0) for h in range(24)]
    rate = [8.95 * (0.8 if h in SOLAR else 1.2 if 18 <= h < 22 else 1.0) for h in range(24)]
    inp = PlanInput("ajmer_school", date(2024, 4, 16), pv, base, profile.jobs, None, 40.0, 0.95, rate,
                    list(rate), [50.0] * 24, SOLAR)
    return replace(inp, **over)


def test_jobs_move_into_solar_hours_under_contract_demand(school):
    r = plan_day(school_day(school))
    assert isinstance(r, PlanResult) and r.status == "optimal"
    for jid in ("borewell_pump", "laundry"):
        job = next(j for j in school.jobs if j.job_id == jid)
        assert set(range(r.job_starts[jid], r.job_starts[jid] + job.duration_h)) <= SOLAR
    assert max(r.hourly.apparent_kva) <= 40.0
    assert r.plan_cost_inr < r.baseline_cost_inr
    assert r.shifted_energy_kwh > 0


def test_infeasible_reports_minimum_contract_demand(school):
    r = plan_day(school_day(school, contract_demand_kva=8.0))
    assert isinstance(r, Infeasible) and r.min_contract_demand_kva > 8.0
    again = plan_day(school_day(school, contract_demand_kva=r.min_contract_demand_kva + 1e-3))
    assert isinstance(again, PlanResult)


def _battery(pack_cost: float) -> Battery:
    return Battery(usable_kwh=20, max_power_kw=10, soc_min_kwh=2, soc_max_kwh=19, eta_charge=0.96,
                   eta_discharge=0.96, pack_cost_inr=pack_cost, cycle_life=6000, initial_soc_kwh=6)


def test_battery_cycles_when_peak_beats_wear(school):
    # gross-metering style day: exports are worth little, evening imports are expensive
    inp = school_day(school, battery=_battery(60_000), export_rate=[3.26] * 24)
    r = plan_day(inp)
    assert sum(r.hourly.discharge_kwh) > 5
    assert len(r.hourly.soc_kwh) == 24 and len(r.hourly.charge_kwh) == 24
    assert r.wear_cost_inr_per_kwh == pytest.approx(60_000 / (6000 * 20))


def test_battery_idle_when_wear_is_higher(school):
    inp = school_day(school, battery=_battery(6000 * 20 * 15.0), export_rate=[3.26] * 24)  # ₹15/kWh wear
    r = plan_day(inp)
    assert sum(r.hourly.discharge_kwh) == pytest.approx(0.0, abs=1e-6)
