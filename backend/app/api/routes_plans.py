from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.core.loadprofile.builder import ProfileInconsistent
from app.core.models import MeteringType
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
