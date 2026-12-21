from fastapi import APIRouter, Request
from pydantic import BaseModel

from app.core.data.sites import SiteNotFound
from app.core.models import ProfileInvalid, SiteProfile, SiteProfileInput
from app.deps import registry
from app.errors import ApiError

router = APIRouter(tags=["sites"])


class CreateSiteRequest(BaseModel):
    name: str = ""
    profile: SiteProfileInput


@router.get("/sites")
def list_sites(request: Request) -> list[dict]:
    return [s.model_dump() for s in registry(request).list_sites()]


@router.get("/sites/{site_id}")
def get_site(site_id: str, request: Request) -> SiteProfile:
    try:
        return registry(request).get_profile(site_id)
    except SiteNotFound as exc:
        raise ApiError(404, "site_not_found", f"No site with id {site_id}.") from exc


@router.post("/sites", status_code=201)
def create_site(body: CreateSiteRequest, request: Request) -> dict:
    try:
        profile = registry(request).create_custom_site(body.profile, name=body.name)
    except ProfileInvalid as exc:
        raise ApiError(422, "invalid", "Some profile fields are invalid.", exc.fields) from exc
    return {"site_id": profile.site_id, "data_site_id": profile.data_site_id}


@router.put("/sites/{site_id}/profile")
def update_profile(site_id: str, body: SiteProfileInput, request: Request) -> SiteProfile:
    try:
        return registry(request).update_profile(site_id, body)
    except SiteNotFound as exc:
        raise ApiError(404, "site_not_found", f"No site with id {site_id}.") from exc
    except ProfileInvalid as exc:
        raise ApiError(422, "invalid", "Some profile fields are invalid.", exc.fields) from exc
