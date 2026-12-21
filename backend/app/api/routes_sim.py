from fastapi import APIRouter, Request

from app.core.pv.service import site_yield
from app.deps import confirmed_profile, registry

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
