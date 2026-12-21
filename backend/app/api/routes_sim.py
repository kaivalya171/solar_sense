from fastapi import APIRouter, Request

from app.core.loadprofile.builder import ProfileInconsistent
from app.core.pv.service import site_yield
from app.core.reality.impact import impact
from app.core.reality.service import site_reality
from app.core.reality.waterfall import NoTariff
from app.deps import confirmed_profile, registry
from app.errors import ApiError

router = APIRouter(tags=["simulation"])


@router.get("/sim/yield")
def sim_yield(site_id: str, request: Request) -> dict:
    confirmed_profile(request, site_id)
    reg = registry(request)
    r = site_yield(reg, site_id)
    return {
        "site_id": site_id,
        "monthly": r.monthly(),
        "annual_clean_kwh": float(r.clean_kwh.sum()),
        "annual_soiled_kwh": float(r.soiled_kwh.sum()),
        "attribution": reg.get_year(site_id).attribution,
    }


def reality_or_error(request: Request, site_id: str):
    profile = confirmed_profile(request, site_id)
    try:
        return site_reality(registry(request), site_id, profile)
    except ProfileInconsistent as exc:
        raise ApiError(422, "profile_inconsistent", str(exc), {"monthly_units": f"month {exc.month}"}) from exc
    except NoTariff as exc:
        raise ApiError(422, "no_tariff_match", f"No tariff category matches: {exc}") from exc


@router.get("/reality")
def get_reality(site_id: str, request: Request) -> dict:
    body = reality_or_error(request, site_id).to_json()
    body["attribution"] = registry(request).get_year(site_id).attribution
    return body


@router.get("/impact")
def get_impact(site_id: str, request: Request) -> dict:
    shifted = getattr(request.app.state, "shifted_energy", lambda reg, sid: None)(registry(request), site_id)
    return impact(reality_or_error(request, site_id), shifted).to_json()
