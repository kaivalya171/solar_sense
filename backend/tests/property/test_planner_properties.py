"""Planner properties.

Property 14: Every job runs once, fully, inside its window. Validates: Requirements 8.1, 8.2
Property 15: Contract demand is never exceeded. Validates: Requirements 8.3
Property 16: Hourly energy balance. Validates: Requirements 8.4
Property 17: Optimal on small instances. Validates: Requirements 8.5
Property 18: Plan never costs more than a feasible baseline. Validates: Requirements 8.7
Property 19: Battery stays in bounds and never charges and discharges together. Validates: Requirements 9.2, 9.3
Property 20: Uneconomic battery is not discharged. Validates: Requirements 9.5
Property 21: Export stays under the cap. Validates: Requirements 9.6
"""

from datetime import date

import pytest
from hypothesis import HealthCheck, assume, given, settings
from hypothesis import strategies as st

from app.core.models import Battery, Job
from app.core.optimizer.baseline import brute_force
from app.core.optimizer.milp import Infeasible, PlanInput, baseline, plan_day

settings.register_profile("planner", max_examples=100, deadline=None,
                          suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much])
planner_settings = settings.get_profile("planner")
hour_vals = lambda lo, hi: st.lists(st.floats(lo, hi).map(lambda x: round(x, 2)), min_size=24, max_size=24)  # noqa: E731


@st.composite
def jobs(draw, max_jobs=3, max_window=12):
    out = []
    for i in range(draw(st.integers(1, max_jobs))):
        ws = draw(st.integers(0, 22))
        we = draw(st.integers(ws + 1, min(24, ws + max_window)))
        dur = draw(st.integers(1, min(3, we - ws)))
        out.append(Job(job_id=f"j{i}", name=f"job {i}", kw=draw(st.floats(0.5, 8).map(lambda x: round(x, 2))),
                       duration_h=dur, window_start=ws, window_end=we,
                       usual_start=draw(st.integers(ws, we - dur)),
                       power_factor=draw(st.floats(0.7, 1.0).map(lambda x: round(x, 2)))))
    return out


@st.composite
def batteries(draw, wear_inr=None):
    usable = draw(st.floats(5, 30))
    lo = draw(st.floats(0, usable * 0.3))
    hi = draw(st.floats(lo + 0.5, usable))
    init = draw(st.floats(lo, hi))
    cycles = 5000
    pack = (wear_inr if wear_inr is not None else draw(st.floats(0.5, 20))) * cycles * usable
    return Battery(usable_kwh=usable, max_power_kw=draw(st.floats(1, 10)), soc_min_kwh=lo, soc_max_kwh=hi,
                   eta_charge=draw(st.floats(0.85, 1.0)), eta_discharge=draw(st.floats(0.85, 1.0)),
                   pack_cost_inr=pack, cycle_life=cycles, initial_soc_kwh=init)


@st.composite
def plan_inputs(draw, battery=None, max_jobs=3, max_window=12, cd=None):
    js = draw(jobs(max_jobs, max_window))
    imp_rate = draw(hour_vals(2, 12))
    exp_rate = [round(min(r, draw(st.floats(0, 12))), 2) for r in imp_rate]  # export never worth more
    bat = draw(batteries()) if battery is None and draw(st.booleans()) else (battery or None)
    if battery is False:
        bat = None
    return PlanInput(
        site_id="p", day=date(2024, 4, 16), pv_kwh=draw(hour_vals(0, 25)), base_kwh=draw(hour_vals(0, 10)),
        jobs=js, battery=bat, contract_demand_kva=cd if cd is not None else draw(st.floats(5, 60)),
        base_power_factor=draw(st.floats(0.8, 1.0)), import_rate=imp_rate, export_rate=exp_rate,
        export_cap_kwh=draw(st.lists(st.floats(0, 30), min_size=24, max_size=24)),
        solar_hours=frozenset(range(9, 17)))


def solved(inp):
    r = plan_day(inp)
    assume(not isinstance(r, Infeasible))
    return r


@planner_settings
@given(plan_inputs())
def test_property_14_jobs_once_in_window(inp):
    r = solved(inp)
    for j in inp.jobs:
        s = r.job_starts[j.job_id]
        assert j.window_start <= s and s + j.duration_h <= j.window_end
    expected = [sum(j.kw for j in inp.jobs if r.job_starts[j.job_id] <= h < r.job_starts[j.job_id] + j.duration_h)
                for h in range(24)]
    assert r.hourly.jobs_kwh == pytest.approx(expected)


@planner_settings
@given(plan_inputs())
def test_property_15_contract_demand_never_exceeded(inp):
    r = solved(inp)
    assert max(r.hourly.apparent_kva) <= inp.contract_demand_kva + 1e-6


@planner_settings
@given(plan_inputs())
def test_property_16_energy_balance(inp):
    h_ = solved(inp).hourly
    for h in range(24):
        supply = h_.pv_kwh[h] + h_.import_kwh[h] + h_.discharge_kwh[h]
        demand = h_.base_kwh[h] + h_.jobs_kwh[h] + h_.export_kwh[h] + h_.charge_kwh[h] + h_.curtail_kwh[h]
        assert supply == pytest.approx(demand, abs=1e-5)


@planner_settings
@given(plan_inputs(battery=False, max_jobs=3, max_window=6))
def test_property_17_optimal_on_small_instances(inp):
    best = brute_force(inp)
    assume(best is not None)
    r = solved(inp)
    assert r.plan_cost_inr == pytest.approx(best, rel=1e-3, abs=1e-4)


@planner_settings
@given(plan_inputs())
def test_property_18_never_worse_than_feasible_baseline(inp):
    base = baseline(inp)
    assume(base.respects_contract_demand)
    r = solved(inp)
    assert r.plan_cost_inr <= base.cost_inr + 1e-6


@planner_settings
@given(plan_inputs(battery=None))
def test_property_19_battery_bounds_and_exclusivity(inp):
    assume(inp.battery is not None)
    r = solved(inp)
    b = inp.battery
    for h in range(24):
        assert b.soc_min_kwh - 1e-6 <= r.hourly.soc_kwh[h] <= b.soc_max_kwh + 1e-6
        assert min(r.hourly.charge_kwh[h], r.hourly.discharge_kwh[h]) <= 1e-6


@planner_settings
@given(st.data())
def test_property_20_uneconomic_battery_not_discharged(data):
    inp = data.draw(plan_inputs(battery=False))
    top = max(max(inp.import_rate), max(inp.export_rate))
    bat = data.draw(batteries(wear_inr=top * data.draw(st.floats(1.01, 3))))
    r = solved(PlanInput(**{**inp.__dict__, "battery": bat}))
    assert sum(r.hourly.discharge_kwh) <= 1e-6


@planner_settings
@given(plan_inputs())
def test_property_21_export_under_cap(inp):
    r = solved(inp)
    for h in range(24):
        assert r.hourly.export_kwh[h] <= inp.export_cap_kwh[h] + 1e-6
