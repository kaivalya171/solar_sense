"""Next-day solar forecast with soiling carried forward, and cleaning advice (Requirements 7.1–7.4, 1.5–1.7).

"Today" is the configured demo date. Tomorrow's weather comes from the WeatherClient (live or
stored). The 20-day outlook used for cleaning advice comes from the stored year.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

import pandas as pd

from app.core.data.assumptions import get_register
from app.core.data.sites import TZ, SiteRegistry, SiteYear
from app.core.data.weather_client import WeatherClient, stored_day
from app.core.forecast.cleaning import (
    CANDIDATE_DAYS,
    HORIZON_DAYS,
    CleaningAdvice,
    cleaning_advice,
    cleaning_cost_inr,
)
from app.core.models import PVSystem, SiteProfile
from app.core.pv.service import profile_cleaning_hours
from app.core.pv.soiling import mass_at_end, soiling_ratio_from_register
from app.core.pv.yield_sim import clean_ac_energy


@dataclass(frozen=True)
class ForecastResult:
    site_id: str
    day: date
    source: str
    notice: str | None
    hourly_kwh: list[float]
    hourly_clean_kwh: list[float]
    soiling_ratio: float
    cleaning: CleaningAdvice
    attribution: list[str]
    today: date

    def to_json(self) -> dict:
        c = self.cleaning
        return {
            "site_id": self.site_id, "day": self.day.isoformat(), "source": self.source, "notice": self.notice,
            "hourly_kwh": self.hourly_kwh, "hourly_clean_kwh": self.hourly_clean_kwh,
            "soiling_ratio": self.soiling_ratio, "attribution": self.attribution,
            "cleaning": {
                "no_cleaning": c.no_cleaning,
                "recommended_day": (self.today + timedelta(days=c.recommended_day)).isoformat()
                if c.recommended_day else None,
                "recovered_kwh": c.recovered_kwh, "recovered_value_inr": c.recovered_value_inr,
                "cleaning_cost_inr": c.cleaning_cost_inr, "max_value_inr": c.max_value_inr,
            },
        }


def _in_year(year: SiteYear, d: date) -> date:
    y = year.frame.index[0].year
    try:
        return d.replace(year=y)
    except ValueError:
        return d.replace(year=y, day=28)


def _cleanings_before(pv: PVSystem, year: SiteYear, end: pd.Timestamp) -> list[datetime]:
    out = []
    for h in profile_cleaning_hours(pv):
        ts = pd.Timestamp(h.replace(year=year.frame.index[0].year)).tz_localize(TZ)
        if ts <= end:
            out.append(ts.to_pydatetime())
    return out


def soiling_mass_today(year: SiteYear, pv: PVSystem, today: date) -> float:
    end = pd.Timestamp(_in_year(year, today)).tz_localize(TZ) + pd.Timedelta(hours=23)
    frame = year.frame.loc[:end]
    return mass_at_end(frame, pv, _cleanings_before(pv, year, end))


def _daily(series: pd.Series) -> list[float]:
    return [float(v) for v in series.groupby(series.index.normalize()).sum().to_numpy()]


def outlook_advice(year: SiteYear, profile: SiteProfile, today: date, mass0: float,
                   value_per_kwh: float) -> CleaningAdvice:
    start = pd.Timestamp(_in_year(year, today) + timedelta(days=1)).tz_localize(TZ)
    days = CANDIDATE_DAYS + HORIZON_DAYS - 1
    frame = year.frame.loc[start: start + pd.Timedelta(hours=24 * days - 1)]
    if len(frame) < 24 * days:  # near the end of the stored year: wrap to its start
        frame = pd.concat([frame, year.frame.iloc[: 24 * days - len(frame)]])
        frame.index = pd.date_range(start, periods=len(frame), freq="h")
    clean = clean_ac_energy(frame, year.latitude, year.longitude, profile.pv)
    base = _daily(clean * soiling_ratio_from_register(frame, profile.pv, [], mass0))
    cleaned = {}
    for d in range(1, CANDIDATE_DAYS + 1):
        when = (start + pd.Timedelta(days=d - 1, hours=8)).to_pydatetime()
        cleaned[d] = _daily(clean * soiling_ratio_from_register(frame, profile.pv, [when], mass0))
    reg = get_register()
    cost_cfg = reg.value("cleaning_cost_inr")
    cost = cleaning_cost_inr(profile.pv.kwp, float(cost_cfg["per_kwp"]), float(cost_cfg["minimum"]))
    return cleaning_advice(base, cleaned, value_per_kwh, cost)


def tomorrow(registry: SiteRegistry, site_id: str, today: date, client: WeatherClient,
             value_per_kwh: float) -> ForecastResult:
    profile = registry.confirmed_profile(site_id)
    year = registry.get_year(site_id)
    day = today + timedelta(days=1)
    weather = client.next_day(year, day)
    frame = weather.frame.copy()
    frame.index = pd.date_range(pd.Timestamp(datetime.combine(day, time())).tz_localize(TZ), periods=24, freq="h")
    mass0 = soiling_mass_today(year, profile.pv, today)
    clean = clean_ac_energy(frame, year.latitude, year.longitude, profile.pv)
    ratio = soiling_ratio_from_register(frame, profile.pv, [], mass0)
    soiled = clean * ratio
    daylight = clean > 0
    mean_ratio = float(ratio[daylight].mean()) if daylight.any() else float(ratio.mean())
    advice = outlook_advice(year, profile, today, mass0, value_per_kwh)
    return ForecastResult(site_id, day, weather.source, weather.notice, [float(v) for v in soiled],
                          [float(v) for v in clean], mean_ratio, advice, weather.attribution, today)


__all__ = ["ForecastResult", "tomorrow", "stored_day", "soiling_mass_today"]
