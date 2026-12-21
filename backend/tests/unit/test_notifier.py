from datetime import UTC, date, datetime

from app.core.models import Alert, Job, Plan, PlanHourly
from app.core.plans.notifier import Notifier
from app.core.plans.store_sqlite import SqlitePlanStore

NOW = datetime(2024, 5, 20, 18, tzinfo=UTC)
Z = [0.0] * 24
JOBS = [Job(job_id="pump", name="Borewell pump", kw=7.5, duration_h=3, window_start=6, window_end=19,
            usual_start=16)]


class FakeSNS:
    def __init__(self, fail=False):
        self.sent, self.fail = [], fail

    def publish(self, **kw):
        if self.fail:
            raise RuntimeError("SNS down")
        self.sent.append(kw)


def _plan():
    return Plan(plan_id="ajmer_school~2024-05-21~v1", site_id="ajmer_school", day=date(2024, 5, 21), version=1,
                state="Approved", origin="planner", created_at=NOW, job_starts={"pump": 9},
                hourly=PlanHourly(**{k: Z for k in PlanHourly.model_fields}), plan_cost_inr=1, baseline_cost_inr=2)


def test_replan_warning_and_approval_published():
    sns = FakeSNS()
    n = Notifier(SqlitePlanStore(), "arn:aws:sns:us-east-1:1:t", sns_client=sns)
    for kind in ("replan", "penalty_warning"):
        n.notify(Alert(alert_id=kind, site_id="ajmer_school", kind=kind, message=f"{kind} msg", created_at=NOW), kind)
    n.plan_approved(_plan(), JOBS, NOW)
    assert [m["MessageAttributes"]["kind"]["StringValue"] for m in sns.sent] == ["replan", "penalty_warning",
                                                                                 "plan_approved"]
    assert "Borewell pump: 09:00–12:00" in sns.sent[-1]["Message"]


def test_failed_publish_keeps_alert():
    store = SqlitePlanStore()
    n = Notifier(store, "arn:aws:sns:us-east-1:1:t", sns_client=FakeSNS(fail=True))
    n.notify(Alert(alert_id="a", site_id="ajmer_school", kind="replan", message="m", created_at=NOW), "s")
    assert [a.alert_id for a in store.list_alerts("ajmer_school")] == ["a"]


def test_approval_endpoint_creates_alert(client):
    pid = client.post("/plans", json={"site_id": "ajmer_school"}).json()["plan_id"]
    client.post(f"/plans/{pid}/approve")
    alerts = client.get("/alerts", params={"site_id": "ajmer_school"}).json()
    assert alerts[0]["kind"] == "plan_approved" and "Borewell pump" in alerts[0]["message"]
