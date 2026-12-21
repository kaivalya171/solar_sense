"""Scheduler tick and the Inject_Cloud demo control (Requirements 10.9, 10.10)."""

import hmac
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.deps import confirmed_profile
from app.errors import ApiError

router = APIRouter(tags=["events"])
IST = ZoneInfo("Asia/Kolkata")


class TickEvent(BaseModel):
    source: str
    secret: str
    now_hour: int | None = Field(default=None, ge=0, le=23)


class InjectCloudRequest(BaseModel):
    site_id: str
    hours: list[int] = Field(min_length=1)
    fraction: float = Field(gt=0, le=1)
    now_hour: int | None = Field(default=None, ge=0, le=23)


def _now() -> datetime:
    return datetime.now(IST)


@router.post("/events")
def scheduler_tick(body: TickEvent, request: Request) -> list[dict]:
    expected = request.app.state.settings.events_secret
    if body.source != "solarsense.tick" or not hmac.compare_digest(body.secret, expected):
        raise ApiError(403, "forbidden", "Invalid scheduler event.")
    now = _now()
    hour = body.now_hour if body.now_hour is not None else now.hour
    return [o.to_json() for o in request.app.state.monitor.run_all(hour, now)]


@router.post("/demo/inject-cloud")
def inject_cloud(body: InjectCloudRequest, request: Request) -> dict:
    confirmed_profile(request, body.site_id)
    if any(h < 0 or h > 23 for h in body.hours):
        raise ApiError(422, "invalid", "Hours must be between 0 and 23.", {"hours": "0-23 only"})
    now = _now()
    hour = body.now_hour if body.now_hour is not None else now.hour
    return request.app.state.monitor.inject_cloud(body.site_id, body.hours, body.fraction, hour, now).to_json()
