"""Plan lifecycle (Requirements 10.1–10.4, 11.16).

New plans are Proposed. Only `approve` produces an Approved plan; it supersedes the previous
Approved plan for the same site and date in one transaction. Rejecting leaves the Approved plan
unchanged. Plan ids encode their key: "<site_id>~<YYYY-MM-DD>~v<version>".
"""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel

from app.core.models import Alert, Plan, PlanHourly


class InvalidTransition(Exception):
    pass


class PlanNotFound(KeyError):
    pass


class PlanDraft(BaseModel):
    site_id: str
    day: date
    origin: Literal["planner", "replan", "advisor"]
    reason: str = ""
    job_starts: dict[str, int]
    hourly: PlanHourly
    plan_cost_inr: float
    baseline_cost_inr: float


class ForecastOverride(BaseModel):
    site_id: str
    day: date
    hours: list[int]
    fraction: float
    created_at: datetime


class Feedback(BaseModel):
    session_id: str
    message_id: str
    rating: Literal["up", "down"]
    created_at: datetime


def plan_id_for(site_id: str, day: date, version: int) -> str:
    return f"{site_id}~{day.isoformat()}~v{version}"


def parse_plan_id(plan_id: str) -> tuple[str, date, int]:
    try:
        site_id, day, v = plan_id.rsplit("~", 2)
        return site_id, date.fromisoformat(day), int(v.removeprefix("v"))
    except ValueError as exc:
        raise PlanNotFound(plan_id) from exc


def new_alert_id() -> str:
    return uuid.uuid4().hex[:12]


class PlanStore(ABC):
    @abstractmethod
    def create_proposed(self, draft: PlanDraft, now: datetime) -> Plan: ...

    @abstractmethod
    def get(self, plan_id: str) -> Plan: ...

    @abstractmethod
    def approve(self, plan_id: str) -> tuple[Plan, Plan | None]:
        """Return (approved plan, superseded plan or None)."""

    @abstractmethod
    def reject(self, plan_id: str) -> Plan: ...

    @abstractmethod
    def approved_for(self, site_id: str, day: date) -> Plan | None: ...

    @abstractmethod
    def list_for(self, site_id: str, day: date) -> list[Plan]: ...

    @abstractmethod
    def active_sites(self, day: date) -> list[str]: ...

    @abstractmethod
    def add_alert(self, alert: Alert) -> None: ...

    @abstractmethod
    def list_alerts(self, site_id: str) -> list[Alert]: ...

    @abstractmethod
    def put_override(self, ov: ForecastOverride) -> None: ...

    @abstractmethod
    def overrides_for(self, site_id: str, day: date) -> list[ForecastOverride]: ...

    @abstractmethod
    def record_feedback(self, fb: Feedback) -> None: ...

    @abstractmethod
    def list_feedback(self, session_id: str) -> list[Feedback]: ...


def build_plan(draft: PlanDraft, version: int, now: datetime, supersedes: str | None = None) -> Plan:
    return Plan(plan_id=plan_id_for(draft.site_id, draft.day, version), site_id=draft.site_id, day=draft.day,
                version=version, state="Proposed", origin=draft.origin, created_at=now, reason=draft.reason,
                job_starts=draft.job_starts, hourly=draft.hourly, plan_cost_inr=draft.plan_cost_inr,
                baseline_cost_inr=draft.baseline_cost_inr, supersedes=supersedes)
