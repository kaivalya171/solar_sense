"""Reality results for a confirmed profile (yield is cached in pv.service; the waterfall itself is fast)."""

from __future__ import annotations

from app.core.data.sites import SiteRegistry
from app.core.models import SiteProfile
from app.core.pv.service import site_yield
from app.core.reality.waterfall import RealityResult, reality


def site_reality(registry: SiteRegistry, site_id: str, profile: SiteProfile | None = None) -> RealityResult:
    profile = profile or registry.confirmed_profile(site_id)
    return reality(profile, registry.get_year(site_id).frame.index, site_yield(registry, site_id, profile.pv))
