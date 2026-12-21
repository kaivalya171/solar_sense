from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.core.loadprofile.builder import ProfileInconsistent
from app.core.models import Alert, MeteringType, Plan
from app.core.optimizer.milp import Infeasible, PlanResult
from app.core.plans.store import InvalidTransition, PlanDraft, PlanNotFound
from app.core.reality.waterfall import NoTariff
from app.deps import confirmed_profile
from app.errors import ApiError

router = APIRouter(tags=["plans"])


class PreviewRequest(BaseModel):
    site_id: str
    battery_pack_cost_inr: float | None = Field(default=None, ge=0)
    metering_type: MeteringType | None = None


def services(request: Request):
    return request.app.state.services


@router.post("/plan/preview")
def plan_preview(body: PreviewRequest, request: Request) -> dict:
    """Day-ahead plan for tomorrow; nothing is stored."""
    confirmed_profile(request, body.site_id)
    try:
        result = services(request).preview(body.site_id, body.battery_pack_cost_inr, body.metering_type)
    except ProfileInconsistent as exc:
        raise ApiError(422, "profile_inconsistent", str(exc)) from exc
    except NoTariff as exc:
        raise ApiError(422, "no_tariff_match", f"No tariff category matches: {exc}") from exc
    return result.to_json()


# ---------------------------------------------------------------- lifecycle

class CreatePlanRequest(BaseModel):
    site_id: str


def store(request: Request):
    return request.app.state.plan_store


def now_ist() -> datetime:
    return datetime.now(ZoneInfo("Asia/Kolkata"))


def draft_from(result: PlanResult, origin: str, reason: str) -> PlanDraft:
    return PlanDraft(site_id=result.site_id, day=result.day, origin=origin, reason=reason,
                     job_starts=result.job_starts, hourly=result.hourly, plan_cost_inr=result.plan_cost_inr,
                     baseline_cost_inr=result.baseline_cost_inr)


@router.post("/plans", status_code=201)
def create_plan(body: CreatePlanRequest, request: Request) -> Plan:
    confirmed_profile(request, body.site_id)
    result = services(request).preview(body.site_id)
    if isinstance(result, Infeasible):
        raise ApiError(422, "infeasible", result.to_json()["message"],
                       {"contract_demand_kva": f"minimum {result.min_contract_demand_kva:.1f} kVA"})
    return store(request).create_proposed(draft_from(result, "planner", "Day-ahead plan"), now_ist())


@router.get("/plans")
def list_plans(site_id: str, request: Request, day: date | None = None) -> list[Plan]:
    day = day or services(request).today + timedelta(days=1)
    return store(request).list_for(site_id, day)


def _transition(request: Request, plan_id: str, action: str) -> Plan:
    try:
        if action == "approve":
            plan, _ = store(request).approve(plan_id)
            request.app.state.on_approved(plan)
            return plan
        return store(request).reject(plan_id)
    except PlanNotFound as exc:
        raise ApiError(404, "plan_not_found", f"No plan with id {plan_id}.") from exc
    except InvalidTransition as exc:
        raise ApiError(409, "invalid_transition", str(exc)) from exc


@router.post("/plans/{plan_id}/approve")
def approve_plan(plan_id: str, request: Request) -> Plan:
    return _transition(request, plan_id, "approve")


@router.post("/plans/{plan_id}/reject")
def reject_plan(plan_id: str, request: Request) -> Plan:
    return _transition(request, plan_id, "reject")


@router.get("/alerts")
def list_alerts(site_id: str, request: Request) -> list[Alert]:
    return store(request).list_alerts(site_id)
