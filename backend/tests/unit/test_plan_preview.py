import time
from dataclasses import replace

import pytest

from app.core.models import Job


def test_preview_uses_forecast_by_default(app, client):
    svc = app.state.services
    forecast = svc.forecast("ajmer_school").hourly_kwh
    body = client.post("/plan/preview", json={"site_id": "ajmer_school"}).json()
    assert body["feasible"] and body["hourly"]["pv_kwh"] == pytest.approx(forecast)
    assert body["plan_cost_inr"] <= body["baseline_cost_inr"]
    assert max(body["hourly"]["apparent_kva"]) <= body["contract_demand_kva"]


@pytest.mark.parametrize("site", ["ajmer_school", "jaipur_home"])
def test_preview_for_both_sites(client, site):
    body = client.post("/plan/preview", json={"site_id": site}).json()
    assert body["feasible"] and set(body["job_starts"]) == {j["job_id"] for j in body["jobs"]}
    assert "shifted_energy_kwh" in body


def test_battery_cost_override_changes_dispatch(client):
    cheap = client.post("/plan/preview", json={"site_id": "ajmer_school", "battery_pack_cost_inr": 100000}).json()
    dear = client.post("/plan/preview", json={"site_id": "ajmer_school", "battery_pack_cost_inr": 2_000_000}).json()
    assert sum(cheap["hourly"]["discharge_kwh"]) > 0
    assert sum(dear["hourly"]["discharge_kwh"]) == pytest.approx(0, abs=1e-6)
    assert cheap["plan_cost_inr"] <= dear["plan_cost_inr"]


def test_impact_includes_shifted_energy(client):
    assert client.get("/impact", params={"site_id": "ajmer_school"}).json()["shifted_energy_kwh"] > 0


def test_ten_jobs_with_battery_within_ten_seconds(app):
    svc = app.state.services
    inp = svc.plan_input("ajmer_school")
    extra = [Job(job_id=f"x{i}", name=f"extra {i}", kw=1.0 + 0.3 * i, duration_h=1 + i % 3, window_start=6,
                 window_end=21, usual_start=17, power_factor=0.85) for i in range(10 - len(inp.jobs))]
    inp = replace(inp, jobs=inp.jobs + extra, contract_demand_kva=60.0)
    from app.core.optimizer.milp import PlanResult, plan_day

    t = time.perf_counter()
    result = plan_day(inp)
    assert isinstance(result, PlanResult)
    assert time.perf_counter() - t < 10.0
    assert len(result.job_starts) == 10
