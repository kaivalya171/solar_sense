"""SQL PlanStore shared by SQLite (local runs, tests) and Postgres (hosted deployments)."""

from __future__ import annotations

from datetime import date, datetime

from app.core.models import Alert, Plan
from app.core.plans.sql_db import Db, PostgresDb, SqliteDb
from app.core.plans.store import (
    Feedback,
    ForecastOverride,
    InvalidTransition,
    PlanDraft,
    PlanNotFound,
    PlanStore,
    build_plan,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS plans (plan_id TEXT PRIMARY KEY, site_id TEXT NOT NULL, day TEXT NOT NULL,
                                  version INTEGER NOT NULL, state TEXT NOT NULL, body TEXT NOT NULL,
                                  UNIQUE (site_id, day, version));
CREATE TABLE IF NOT EXISTS approved (site_id TEXT NOT NULL, day TEXT NOT NULL, plan_id TEXT NOT NULL,
                                     PRIMARY KEY (site_id, day));
CREATE TABLE IF NOT EXISTS alerts (alert_id TEXT PRIMARY KEY, site_id TEXT NOT NULL, created_at TEXT NOT NULL,
                                   body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS overrides (site_id TEXT NOT NULL, day TEXT NOT NULL, created_at TEXT NOT NULL,
                                      body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS feedback (session_id TEXT NOT NULL, message_id TEXT NOT NULL, body TEXT NOT NULL,
                                     PRIMARY KEY (session_id, message_id))
"""


class SqlPlanStore(PlanStore):
    def __init__(self, db: Db):
        self._db = db
        db.script(SCHEMA)

    @staticmethod
    def _plan(row) -> Plan:
        return Plan.model_validate_json(row[1]).model_copy(update={"state": row[0]})

    # ------------------------------------------------------------- plans
    def create_proposed(self, draft: PlanDraft, now: datetime) -> Plan:
        with self._db.tx():
            ((n,),) = self._db.execute("SELECT COUNT(*) FROM plans WHERE site_id=? AND day=?",
                                       (draft.site_id, draft.day.isoformat()))
            approved = self.approved_for(draft.site_id, draft.day)
            plan = build_plan(draft, int(n) + 1, now, approved.plan_id if approved else None)
            self._db.execute("INSERT INTO plans (plan_id, site_id, day, version, state, body) VALUES (?,?,?,?,?,?)",
                             (plan.plan_id, plan.site_id, plan.day.isoformat(), plan.version, plan.state,
                              plan.model_dump_json()))
        return plan

    def get(self, plan_id: str) -> Plan:
        rows = self._db.execute("SELECT state, body FROM plans WHERE plan_id=?", (plan_id,))
        if not rows:
            raise PlanNotFound(plan_id)
        return self._plan(rows[0])

    def approve(self, plan_id: str) -> tuple[Plan, Plan | None]:
        with self._db.tx():
            plan = self.get(plan_id)
            if plan.state != "Proposed":
                raise InvalidTransition(f"cannot approve a {plan.state} plan")
            old = self.approved_for(plan.site_id, plan.day)
            if self._db.rowcount("UPDATE plans SET state='Approved' WHERE plan_id=? AND state='Proposed'",
                                 (plan_id,)) != 1:
                raise InvalidTransition("plan state changed concurrently; refresh and retry")
            if old:
                self._db.execute("UPDATE plans SET state='Superseded' WHERE plan_id=?", (old.plan_id,))
            self._db.execute("INSERT INTO approved (site_id, day, plan_id) VALUES (?,?,?) "
                             "ON CONFLICT (site_id, day) DO UPDATE SET plan_id = excluded.plan_id",
                             (plan.site_id, plan.day.isoformat(), plan_id))
        superseded = old.model_copy(update={"state": "Superseded"}) if old else None
        return plan.model_copy(update={"state": "Approved"}), superseded

    def reject(self, plan_id: str) -> Plan:
        plan = self.get(plan_id)
        if self._db.rowcount("UPDATE plans SET state='Rejected' WHERE plan_id=? AND state='Proposed'",
                             (plan_id,)) != 1:
            raise InvalidTransition(f"cannot reject a {plan.state} plan")
        return plan.model_copy(update={"state": "Rejected"})

    def approved_for(self, site_id: str, day: date) -> Plan | None:
        rows = self._db.execute("SELECT plan_id FROM approved WHERE site_id=? AND day=?",
                                (site_id, day.isoformat()))
        return self.get(rows[0][0]) if rows else None

    def list_for(self, site_id: str, day: date) -> list[Plan]:
        rows = self._db.execute("SELECT state, body FROM plans WHERE site_id=? AND day=? ORDER BY version",
                                (site_id, day.isoformat()))
        return [self._plan(r) for r in rows]

    def active_sites(self, day: date) -> list[str]:
        return [r[0] for r in self._db.execute("SELECT site_id FROM approved WHERE day=? ORDER BY site_id",
                                               (day.isoformat(),))]

    # ----------------------------------------------------- alerts, etc.
    def add_alert(self, alert: Alert) -> None:
        self._db.execute("INSERT INTO alerts (alert_id, site_id, created_at, body) VALUES (?,?,?,?)",
                         (alert.alert_id, alert.site_id, alert.created_at.isoformat(), alert.model_dump_json()))

    def list_alerts(self, site_id: str) -> list[Alert]:
        rows = self._db.execute("SELECT body FROM alerts WHERE site_id=? ORDER BY created_at DESC", (site_id,))
        # stable newest-first order for alerts created in the same instant
        alerts = [Alert.model_validate_json(r[0]) for r in rows]
        return sorted(alerts, key=lambda a: a.created_at, reverse=True)

    def put_override(self, ov: ForecastOverride) -> None:
        self._db.execute("INSERT INTO overrides (site_id, day, created_at, body) VALUES (?,?,?,?)",
                         (ov.site_id, ov.day.isoformat(), ov.created_at.isoformat(), ov.model_dump_json()))

    def overrides_for(self, site_id: str, day: date) -> list[ForecastOverride]:
        rows = self._db.execute("SELECT body FROM overrides WHERE site_id=? AND day=? ORDER BY created_at",
                                (site_id, day.isoformat()))
        return [ForecastOverride.model_validate_json(r[0]) for r in rows]

    def record_feedback(self, fb: Feedback) -> None:
        self._db.execute("INSERT INTO feedback (session_id, message_id, body) VALUES (?,?,?) "
                         "ON CONFLICT (session_id, message_id) DO UPDATE SET body = excluded.body",
                         (fb.session_id, fb.message_id, fb.model_dump_json()))

    def list_feedback(self, session_id: str) -> list[Feedback]:
        rows = self._db.execute("SELECT body FROM feedback WHERE session_id=?", (session_id,))
        return [Feedback.model_validate_json(r[0]) for r in rows]


class SqlitePlanStore(SqlPlanStore):
    def __init__(self, path: str = ":memory:"):
        super().__init__(SqliteDb(path))


class PostgresPlanStore(SqlPlanStore):
    def __init__(self, url: str):
        super().__init__(PostgresDb(url))
