import pytest

from app.core.plans.monitor import apply_overrides, deviation


def _approved_plan(client):
    pid = client.post("/plans", json={"site_id": "ajmer_school"}).json()["plan_id"]
    client.post(f"/plans/{pid}/approve")
    return pid


def test_inject_cloud_proposes_replan_and_warns(client):
    pid = _approved_plan(client)
    out = client.post("/demo/inject-cloud", json={"site_id": "ajmer_school", "hours": [10, 11, 12, 13, 14, 15],
                                                  "fraction": 1.0, "now_hour": 8}).json()
    assert out["checked"] and out["deviation"] > 0.15
    assert out["replan"]["state"] == "Proposed" and out["replan"]["origin"] == "replan"
    assert out["warnings"] and all(w["projected_kva"] > 0.9 * 30 for w in out["warnings"])
    plans = client.get("/plans", params={"site_id": "ajmer_school"}).json()
    approved = [p for p in plans if p["state"] == "Approved"]
    assert [p["plan_id"] for p in approved] == [pid]  # the Approved plan is unchanged
    kinds = {a["kind"] for a in client.get("/alerts", params={"site_id": "ajmer_school"}).json()}
    assert {"replan", "penalty_warning", "plan_approved"} <= kinds


def test_replan_keeps_started_jobs_and_early_hours(client):
    _approved_plan(client)
    approved = client.get("/plans", params={"site_id": "ajmer_school"}).json()[0]
    out = client.post("/demo/inject-cloud", json={"site_id": "ajmer_school", "hours": [13, 14, 15, 16],
                                                  "fraction": 0.9, "now_hour": 12}).json()
    replan = out["replan"]
    assert replan is not None
    for jid, start in approved["job_starts"].items():
        if start <= 12:
            assert replan["job_starts"][jid] == start
    for key in ("import_kwh", "jobs_kwh"):
        assert replan["hourly"][key][:13] == pytest.approx(approved["hourly"][key][:13])


def test_small_change_does_not_replan(client):
    _approved_plan(client)
    out = client.post("/demo/inject-cloud", json={"site_id": "ajmer_school", "hours": [7], "fraction": 0.1,
                                                  "now_hour": 6}).json()
    assert out["replan"] is None and out["deviation"] <= 0.15


def test_scheduler_tick_checks_active_sites_and_rejects_wrong_secret(app, client):
    _approved_plan(client)
    secret = app.state.settings.events_secret
    assert client.post("/events", json={"source": "solarsense.tick", "secret": "nope"}).status_code == 403
    out = client.post("/events", json={"source": "solarsense.tick", "secret": secret, "now_hour": 9}).json()
    assert [o["site_id"] for o in out] == ["ajmer_school"] and out[0]["checked"]


def test_inject_cloud_validation(client):
    assert client.post("/demo/inject-cloud", json={"site_id": "ajmer_school", "hours": [25],
                                                   "fraction": 0.5}).status_code == 422
    assert client.post("/demo/inject-cloud", json={"site_id": "ajmer_school", "hours": [12],
                                                   "fraction": 0}).status_code == 422


def test_helpers():
    assert apply_overrides([10.0] * 24, []) == [10.0] * 24
    assert deviation([5.0] * 24, [10.0] * 24, 11) == pytest.approx(0.5)
    assert deviation([1.0] * 24, [0.0] * 24, 3) == 0.0
