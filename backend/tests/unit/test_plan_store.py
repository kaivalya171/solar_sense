from datetime import UTC, date, datetime

import boto3
import pytest
from moto import mock_aws

from app.core.models import Alert, PlanHourly
from app.core.plans.store import Feedback, ForecastOverride, InvalidTransition, PlanDraft
from app.core.plans.store_dynamo import DynamoPlanStore
from app.core.plans.store_sqlite import PostgresPlanStore, SqlitePlanStore

DAY = date(2024, 5, 21)
NOW = datetime(2024, 5, 20, 18, 0, tzinfo=UTC)
Z = [0.0] * 24
HOURLY = PlanHourly(pv_kwh=Z, base_kwh=Z, jobs_kwh=Z, import_kwh=Z, export_kwh=Z, charge_kwh=Z,
                    discharge_kwh=Z, soc_kwh=Z, curtail_kwh=Z, apparent_kva=Z)


def draft(site="ajmer_school", origin="planner"):
    return PlanDraft(site_id=site, day=DAY, origin=origin, job_starts={"pump": 9}, hourly=HOURLY,
                     plan_cost_inr=100.0, baseline_cost_inr=120.0)


@pytest.fixture(scope="session")
def pg_uri(tmp_path_factory):
    pgserver = pytest.importorskip("pgserver")
    srv = pgserver.get_server(str(tmp_path_factory.mktemp("pg")), cleanup_mode="stop")
    yield srv.get_uri()


@pytest.fixture(params=["sqlite", "dynamo", "postgres"])
def store(request):
    if request.param == "sqlite":
        yield SqlitePlanStore()
        return
    if request.param == "postgres":
        import psycopg

        uri = request.getfixturevalue("pg_uri")
        with psycopg.connect(uri, autocommit=True) as c:
            for t in ("plans", "approved", "alerts", "overrides", "feedback"):
                c.execute(f"DROP TABLE IF EXISTS {t}")
        s = PostgresPlanStore(uri)
        yield s
        s._db.close()
        return
    with mock_aws():
        boto3.client("dynamodb", region_name="us-east-1").create_table(
            TableName="t", BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[{"AttributeName": "PK", "AttributeType": "S"},
                                  {"AttributeName": "SK", "AttributeType": "S"}],
            KeySchema=[{"AttributeName": "PK", "KeyType": "HASH"}, {"AttributeName": "SK", "KeyType": "RANGE"}])
        yield DynamoPlanStore("t", "us-east-1")


def test_new_plans_are_proposed_with_versions(store):
    a, b = store.create_proposed(draft(), NOW), store.create_proposed(draft(), NOW)
    assert (a.state, a.version, b.version) == ("Proposed", 1, 2)
    assert [p.plan_id for p in store.list_for("ajmer_school", DAY)] == [a.plan_id, b.plan_id]


def test_approving_twice_leaves_one_approved(store):
    a, b = store.create_proposed(draft(), NOW), store.create_proposed(draft(), NOW)
    store.approve(a.plan_id)
    approved, superseded = store.approve(b.plan_id)
    states = {p.plan_id: p.state for p in store.list_for("ajmer_school", DAY)}
    assert states == {a.plan_id: "Superseded", b.plan_id: "Approved"}
    assert superseded.plan_id == a.plan_id and store.approved_for("ajmer_school", DAY).plan_id == b.plan_id
    assert store.active_sites(DAY) == ["ajmer_school"]


def test_reject_keeps_approved_and_invalid_transitions_fail(store):
    a, b = store.create_proposed(draft(), NOW), store.create_proposed(draft(), NOW)
    store.approve(a.plan_id)
    assert store.reject(b.plan_id).state == "Rejected"
    assert store.approved_for("ajmer_school", DAY).plan_id == a.plan_id
    with pytest.raises(InvalidTransition):
        store.approve(b.plan_id)
    with pytest.raises(InvalidTransition):
        store.reject(a.plan_id)


def test_alerts_overrides_feedback(store):
    store.add_alert(Alert(alert_id="x1", site_id="ajmer_school", kind="replan", message="m", created_at=NOW))
    assert [a.alert_id for a in store.list_alerts("ajmer_school")] == ["x1"]
    store.put_override(ForecastOverride(site_id="ajmer_school", day=DAY, hours=[12, 13], fraction=0.6,
                                        created_at=NOW))
    assert store.overrides_for("ajmer_school", DAY)[0].hours == [12, 13]
    store.record_feedback(Feedback(session_id="s", message_id="m1", rating="up", created_at=NOW))
    assert store.list_feedback("s")[0].rating == "up"


def test_lifecycle_endpoints(client):
    a = client.post("/plans", json={"site_id": "ajmer_school"})
    assert a.status_code == 201 and a.json()["state"] == "Proposed"
    b = client.post("/plans", json={"site_id": "ajmer_school"}).json()
    assert client.post(f"/plans/{a.json()['plan_id']}/approve").json()["state"] == "Approved"
    assert client.post(f"/plans/{b['plan_id']}/reject").json()["state"] == "Rejected"
    assert client.post(f"/plans/{b['plan_id']}/approve").status_code == 409
    assert client.post("/plans/nope~2024-01-01~v1/approve").status_code == 404
    listed = client.get("/plans", params={"site_id": "ajmer_school"}).json()
    assert [p["state"] for p in listed] == ["Approved", "Rejected"]


def test_postgres_profile_store(pg_uri):
    from app.core.data.profile_store import PostgresProfileStore

    st = PostgresProfileStore(pg_uri)
    st.put("custom-1", {"a": 1})
    st.put("custom-1", {"a": 2})
    assert st.get("custom-1") == {"a": 2} and "custom-1" in st.list_ids() and st.get("nope") is None
