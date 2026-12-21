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


@router.get("/bill/monthly")
def bill_monthly(site_id: str, request: Request, month: int = 5, with_solar: bool = True) -> dict:
    """Itemised bill for one month of the simulated year, with or without solar."""
    from app.core.billing.engine import compute_bill
    from app.core.models import YearMonth
    from app.core.reality.waterfall import rules_for

    if not 1 <= month <= 12:
        raise ApiError(422, "invalid", "month must be 1-12", {"month": "1-12"})
    profile = confirmed_profile(request, site_id)
    r = reality_or_error(request, site_id)
    imp = r.flows.imp if with_solar else r.flows.load
    exp = r.flows.exp if with_solar else r.flows.exp * 0
    mask = imp.index.month == month
    i = imp[mask].to_numpy()
    bill = compute_bill(rules_for(profile), profile, YearMonth(year=int(imp.index[0].year), month=month),
                        i.tolist(), exp[mask].to_numpy().tolist(),
                        max_demand_kva=float(i.max() / profile.base_power_factor))
    return bill.model_dump(mode="json")
