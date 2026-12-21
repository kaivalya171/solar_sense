"""Per-site yield with cleaning events from the profile; cached per profile version."""

from __future__ import annotations

from datetime import datetime, time
from functools import lru_cache

from app.core.data.sites import SiteRegistry, SiteYear
from app.core.models import PVSystem
from app.core.pv.yield_sim import YieldResult, simulate


def profile_cleaning_hours(pv: PVSystem) -> list[datetime]:
    return [datetime.combine(pv.last_cleaned, time(8))] if pv.last_cleaned else []


@lru_cache(maxsize=32)
def _cached(year: SiteYear, pv_json: str) -> YieldResult:
    pv = PVSystem.model_validate_json(pv_json)
    cleaning = [h.replace(year=year.frame.index[0].year) for h in profile_cleaning_hours(pv)]
    return simulate(year.frame, year.latitude, year.longitude, pv, cleaning)


def site_yield(registry: SiteRegistry, site_id: str, pv: PVSystem | None = None) -> YieldResult:
    profile = registry.confirmed_profile(site_id)
    year = registry.get_year(site_id)
    return _cached(year, (pv or profile.pv).model_dump_json())
