"""Request-scoped access to shared services stored on app.state."""

from fastapi import Request

from app.core.data.sites import ProfileNotConfirmed, SiteNotFound, SiteRegistry
from app.core.models import SiteProfile
from app.errors import ApiError


def registry(request: Request) -> SiteRegistry:
    return request.app.state.registry


def confirmed_profile(request: Request, site_id: str) -> SiteProfile:
    try:
        return registry(request).confirmed_profile(site_id)
    except SiteNotFound as exc:
        raise ApiError(404, "site_not_found", f"No site with id {site_id}.") from exc
    except ProfileNotConfirmed as exc:
        raise ApiError(409, "profile_not_confirmed", "Confirm the site profile before running calculations.") from exc
