from fastapi import APIRouter, Request

from app.api.routes_sim import reality_or_error
from app.core.forecast.tomorrow import ForecastResult, tomorrow
from app.deps import confirmed_profile, registry

router = APIRouter(tags=["forecast"])


def value_per_kwh(request: Request, site_id: str) -> float:
    r = reality_or_error(request, site_id)
    pv = float(r.flows.pv.sum())
    return r.real_savings_inr / pv if pv > 0 else 0.0


def site_forecast(request: Request, site_id: str) -> ForecastResult:
    confirmed_profile(request, site_id)
    settings = request.app.state.settings
    return tomorrow(registry(request), site_id, settings.demo_date, request.app.state.weather,
                    value_per_kwh(request, site_id))


@router.get("/forecast")
def get_forecast(site_id: str, request: Request) -> dict:
    return site_forecast(request, site_id).to_json()
