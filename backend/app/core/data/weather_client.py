"""Next-day weather and air quality: live Open-Meteo forecast, falling back to stored data (1.5, 1.6)."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date
from typing import Literal

import httpx
import pandas as pd

from app.core.data.sites import TZ, SiteYear

log = logging.getLogger(__name__)

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
AIR_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
WEATHER_VARS = {"shortwave_radiation": "ghi", "direct_normal_irradiance": "dni", "diffuse_radiation": "dhi",
                "temperature_2m": "temp_air", "wind_speed_10m": "wind_speed", "precipitation": "precip_mm"}
AIR_VARS = {"pm2_5": "pm2_5", "pm10": "pm10", "dust": "dust"}
STORED_NOTICE = "Live forecast unavailable; using stored data for this date."


@dataclass(frozen=True)
class WeatherResult:
    frame: pd.DataFrame  # 24 hourly rows, same columns as SiteYear.frame
    source: Literal["live", "stored"]
    notice: str | None
    attribution: list[str]


def stored_day(year: SiteYear, day: date) -> pd.DataFrame:
    """The stored-year rows for the same month and day (mapped into the data year)."""
    data_year = year.frame.index[0].year
    try:
        mapped = day.replace(year=data_year)
    except ValueError:  # 29 Feb into a non-leap year
        mapped = day.replace(year=data_year, day=28)
    start = pd.Timestamp(mapped).tz_localize(TZ)
    return year.frame.loc[start: start + pd.Timedelta(hours=23)]


class WeatherClient:
    def __init__(self, live: bool, timeout_s: float = 10.0, transport: httpx.BaseTransport | None = None):
        self.live = live
        self.timeout_s = timeout_s
        self._transport = transport

    def next_day(self, year: SiteYear, day: date) -> WeatherResult:
        stored = stored_day(year, day)
        if not self.live:
            return WeatherResult(stored, "stored", None, year.attribution)
        try:
            return WeatherResult(self._fetch_live(year, day, stored.columns), "live", None,
                                 ["Weather: Open-Meteo Forecast API, CC BY 4.0",
                                  "Air quality: Open-Meteo Air Quality API (CAMS), CC BY 4.0"])
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            log.warning("live weather failed for %s on %s: %s", year.site_id, day, exc)
            return WeatherResult(stored, "stored", STORED_NOTICE, year.attribution)

    def _fetch_live(self, year: SiteYear, day: date, columns) -> pd.DataFrame:
        common = {"latitude": year.latitude, "longitude": year.longitude, "timezone": TZ,
                  "start_date": day.isoformat(), "end_date": day.isoformat()}
        with httpx.Client(timeout=self.timeout_s, transport=self._transport) as client:
            w = client.get(FORECAST_URL, params={**common, "hourly": ",".join(WEATHER_VARS),
                                                 "wind_speed_unit": "ms"})
            w.raise_for_status()
            a = client.get(AIR_URL, params={**common, "hourly": ",".join(AIR_VARS)})
            a.raise_for_status()
        wh, ah = w.json()["hourly"], a.json()["hourly"]
        idx = pd.DatetimeIndex(pd.to_datetime(wh["time"])).tz_localize(TZ)
        frame = pd.DataFrame({new: wh[old] for old, new in WEATHER_VARS.items()}, index=idx)
        air = pd.DataFrame({new: ah[old] for old, new in AIR_VARS.items()},
                           index=pd.DatetimeIndex(pd.to_datetime(ah["time"])).tz_localize(TZ))
        frame = frame.join(air, how="left").astype(float).interpolate(limit_direction="both")
        if len(frame) != 24 or frame.isna().any().any():
            raise ValueError("incomplete live forecast")
        return frame[list(columns)]
