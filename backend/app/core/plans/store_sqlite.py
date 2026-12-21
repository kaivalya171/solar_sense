"""SQLite PlanStore for local runs and tests (use ':memory:' for an isolated store)."""

from __future__ import annotations

import sqlite3
import threading
from datetime import date, datetime

from app.core.models import Alert, Plan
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
CREATE TABLE IF NOT EXISTS plans (plan_id TEXT PRIMARY KEY, site_id TEXT, day TEXT, version INTEGER,
                                  state TEXT, body TEXT, UNIQUE(site_id, day, version));
CREATE TABLE IF NOT EXISTS approved (site_id TEXT, day TEXT, plan_id TEXT, PRIMARY KEY(site_id, day));
CREATE TABLE IF NOT EXISTS alerts (alert_id TEXT PRIMARY KEY, site_id TEXT, created_at TEXT, body TEXT);
CREATE TABLE IF NOT EXISTS overrides (site_id TEXT, day TEXT, created_at TEXT, body TEXT);
CREATE TABLE IF NOT EXISTS feedback (session_id TEXT, message_id TEXT, body TEXT, PRIMARY KEY(session_id, message_id));
"""


class SqlitePlanStore(PlanStore):
    def __init__(self, path: str = ":memory:"):
        self._lock = threading.RLock()
        self._db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._db.executescript(SCHEMA)

    def _plan(self, row) -> Plan:
        plan = Plan.model_validate_json(row[1])
        return plan.model_copy(update={"state": row[0]})

    # ------------------------------------------------------------- plans
    def create_proposed(self, draft: PlanDraft, now: datetime) -> Plan:
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                (n,) = self._db.execute("SELECT COUNT(*) FROM plans WHERE site_id=? AND day=?",
                                        (draft.site_id, draft.day.isoformat())).fetchone()
                approved = self.approved_for(draft.site_id, draft.day)
                plan = build_plan(draft, n + 1, now, approved.plan_id if approved else None)
                self._db.execute("INSERT INTO plans VALUES (?,?,?,?,?,?)",
                                 (plan.plan_id, plan.site_id, plan.day.isoformat(), plan.version, plan.state,
                                  plan.model_dump_json()))
                self._db.execute("COMMIT")
            except Exception:
                self._db.execute("ROLLBACK")
                raise
            return plan

    def get(self, plan_id: str) -> Plan:
        with self._lock:
            row = self._db.execute("SELECT state, body FROM plans WHERE plan_id=?", (plan_id,)).fetchone()
        if not row:
            raise PlanNotFound(plan_id)
        return self._plan(row)

    def approve(self, plan_id: str) -> tuple[Plan, Plan | None]:
        with self._lock:
            plan = self.get(plan_id)
            if plan.state != "Proposed":
                raise InvalidTransition(f"cannot approve a {plan.state} plan")
            old = self.approved_for(plan.site_id, plan.day)
            self._db.execute("BEGIN IMMEDIATE")
            try:
                self._db.execute("UPDATE plans SET state='Approved' WHERE plan_id=?", (plan_id,))
                if old:
                    self._db.execute("UPDATE plans SET state='Superseded' WHERE plan_id=?", (old.plan_id,))
                self._db.execute("INSERT OR REPLACE INTO approved VALUES (?,?,?)",
                                 (plan.site_id, plan.day.isoformat(), plan_id))
                self._db.execute("COMMIT")
            except Exception:
                self._db.execute("ROLLBACK")
                raise
            superseded = old.model_copy(update={"state": "Superseded"}) if old else None
            return plan.model_copy(update={"state": "Approved"}), superseded

    def reject(self, plan_id: str) -> Plan:
        with self._lock:
            plan = self.get(plan_id)
            if plan.state != "Proposed":
                raise InvalidTransition(f"cannot reject a {plan.state} plan")
            self._db.execute("UPDATE plans SET state='Rejected' WHERE plan_id=?", (plan_id,))
            return plan.model_copy(update={"state": "Rejected"})

    def approved_for(self, site_id: str, day: date) -> Plan | None:
        with self._lock:
            row = self._db.execute("SELECT plan_id FROM approved WHERE site_id=? AND day=?",
                                   (site_id, day.isoformat())).fetchone()
            return self.get(row[0]) if row else None

    def list_for(self, site_id: str, day: date) -> list[Plan]:
        with self._lock:
            rows = self._db.execute("SELECT state, body FROM plans WHERE site_id=? AND day=? ORDER BY version",
                                    (site_id, day.isoformat())).fetchall()
        return [self._plan(r) for r in rows]

    def active_sites(self, day: date) -> list[str]:
        with self._lock:
            return [r[0] for r in self._db.execute("SELECT site_id FROM approved WHERE day=? ORDER BY site_id",
                                                   (day.isoformat(),))]

    # ----------------------------------------------------- alerts, etc.
    def add_alert(self, alert: Alert) -> None:
        with self._lock:
            self._db.execute("INSERT INTO alerts VALUES (?,?,?,?)",
                             (alert.alert_id, alert.site_id, alert.created_at.isoformat(), alert.model_dump_json()))

    def list_alerts(self, site_id: str) -> list[Alert]:
        with self._lock:
            rows = self._db.execute("SELECT body FROM alerts WHERE site_id=? ORDER BY created_at DESC, rowid DESC",
                                    (site_id,)).fetchall()
        return [Alert.model_validate_json(r[0]) for r in rows]

    def put_override(self, ov: ForecastOverride) -> None:
        with self._lock:
            self._db.execute("INSERT INTO overrides VALUES (?,?,?,?)",
                             (ov.site_id, ov.day.isoformat(), ov.created_at.isoformat(), ov.model_dump_json()))

    def overrides_for(self, site_id: str, day: date) -> list[ForecastOverride]:
        with self._lock:
            rows = self._db.execute("SELECT body FROM overrides WHERE site_id=? AND day=? ORDER BY created_at",
                                    (site_id, day.isoformat())).fetchall()
        return [ForecastOverride.model_validate_json(r[0]) for r in rows]

    def record_feedback(self, fb: Feedback) -> None:
        with self._lock:
            self._db.execute("INSERT OR REPLACE INTO feedback VALUES (?,?,?)",
                             (fb.session_id, fb.message_id, fb.model_dump_json()))

    def list_feedback(self, session_id: str) -> list[Feedback]:
        with self._lock:
            rows = self._db.execute("SELECT body FROM feedback WHERE session_id=?", (session_id,)).fetchall()
        return [Feedback.model_validate_json(r[0]) for r in rows]
