"""Demo_Site registry, cached site-year loader and custom sites (Requirements 1.1–1.4, 2.3, 2.6)."""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import pandas as pd
from pydantic import BaseModel

from app.core.data.profile_store import ProfileStore
from app.core.models import SiteProfile, SiteProfileInput, validate_profile

TZ = "Asia/Kolkata"
DATA_SITE_FOR_DISCOM = {"JVVNL": "jaipur_home", "AVVNL": "ajmer_school"}


class SiteNotFound(KeyError):
    pass


class ProfileNotConfirmed(Exception):
    pass


class SiteSummary(BaseModel):
    site_id: str
    name: str
    discom: str
    category: str
    city: str
    is_demo: bool


@dataclass(frozen=True)
class SiteMeta:
    site_id: str
    name: str
    city: str
    latitude: float
    longitude: float
    data_year: int
    default_profile: SiteProfile


@dataclass(frozen=True, eq=False)
class SiteYear:
    """One stored year of hourly data, index tz-aware Asia/Kolkata (hour-ending, preceding-hour means)."""

    site_id: str
    latitude: float
    longitude: float
    frame: pd.DataFrame  # ghi, dni, dhi, temp_air, wind_speed, precip_mm, pm2_5, pm10, dust
    weather_source: str
    air_source: str

    @property
    def attribution(self) -> list[str]:
        return [f"Weather: {self.weather_source}, CC BY 4.0", f"Air quality: {self.air_source}, CC BY 4.0"]


def _load_json_frame(path: Path) -> tuple[pd.DataFrame, str]:
    body = json.loads(path.read_text())
    cols = {k: v for k, v in body.items() if isinstance(v, list) and k != "time"}
    idx = pd.DatetimeIndex(pd.to_datetime(body["time"])).tz_localize(TZ)
    return pd.DataFrame(cols, index=idx), body.get("source", "")


@lru_cache(maxsize=8)
def _load_year(site_dir: str, year: int, site_id: str, lat: float, lon: float) -> SiteYear:
    d = Path(site_dir)
    weather, wsrc = _load_json_frame(d / f"weather_{year}.json")
    air, asrc = _load_json_frame(d / f"airq_{year}.json")
    return SiteYear(site_id, lat, lon, weather.join(air, how="left"), wsrc, asrc)


class SiteRegistry:
    def __init__(self, data_dir: Path, store: ProfileStore):
        self._sites_dir = data_dir / "sites"
        self._store = store
        self._demo: dict[str, SiteMeta] = {}
        for site_dir in sorted(p for p in self._sites_dir.iterdir() if (p / "site.json").exists()):
            meta = json.loads((site_dir / "site.json").read_text())
            profile = validate_profile(SiteProfileInput(**meta["profile"]), site_id=meta["site_id"],
                                       data_site_id=meta["site_id"], name=meta["name"])
            self._demo[meta["site_id"]] = SiteMeta(meta["site_id"], meta["name"], meta["city"],
                                                   meta["latitude"], meta["longitude"], meta["data_year"],
                                                   profile)

    # ------------------------------------------------------------ queries
    def demo_ids(self) -> list[str]:
        return list(self._demo)

    def list_sites(self) -> list[SiteSummary]:
        out = []
        for sid in [*self._demo, *[i for i in self._store.list_ids() if i not in self._demo]]:
            p = self.get_profile(sid)
            out.append(SiteSummary(site_id=sid, name=p.name or sid, discom=p.discom, category=p.category,
                                   city=self._demo[p.data_site_id].city, is_demo=sid in self._demo))
        return out

    def get_profile(self, site_id: str) -> SiteProfile:
        stored = self._store.get(site_id)
        if stored is not None:
            return SiteProfile.model_validate(stored)
        if site_id in self._demo:
            return self._demo[site_id].default_profile
        raise SiteNotFound(site_id)

    def confirmed_profile(self, site_id: str) -> SiteProfile:
        """Profiles used in calculations must be confirmed (Requirement 2.3)."""
        profile = self.get_profile(site_id)
        if not profile.confirmed:
            raise ProfileNotConfirmed(site_id)
        return profile

    def meta(self, site_id: str) -> SiteMeta:
        data_site = self.get_profile(site_id).data_site_id
        return self._demo[data_site]

    def get_year(self, site_id: str) -> SiteYear:
        m = self.meta(site_id)
        return _load_year(str(self._sites_dir / m.site_id), m.data_year, m.site_id, m.latitude, m.longitude)

    # ------------------------------------------------------------ changes
    def create_custom_site(self, inp: SiteProfileInput, name: str = "") -> SiteProfile:
        site_id = f"custom-{uuid.uuid4().hex[:12]}"
        data_site = DATA_SITE_FOR_DISCOM.get(inp.discom or "", "")
        profile = validate_profile(inp, site_id=site_id, data_site_id=data_site, name=name or "My site")
        self._store.put(site_id, profile.model_dump(mode="json"))
        return profile

    def update_profile(self, site_id: str, inp: SiteProfileInput) -> SiteProfile:
        current = self.get_profile(site_id)
        data_site = current.data_site_id if site_id in self._demo else DATA_SITE_FOR_DISCOM.get(inp.discom or "", "")
        profile = validate_profile(inp, site_id=site_id, data_site_id=data_site, name=current.name)
        self._store.put(site_id, profile.model_dump(mode="json"))
        return profile
