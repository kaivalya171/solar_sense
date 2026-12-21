"""Download and cache one year of hourly site data for each Demo_Site (Requirement 1.2).

Weather: Open-Meteo historical archive (ERA5), with NASA POWER as fallback for irradiance.
Air quality: Open-Meteo air-quality API (CAMS global, 3-hourly, interpolated to hourly).
Run from backend/:  uv run python ../scripts/fetch_site_data.py [--year 2024]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import httpx
import pandas as pd

DATA = Path(__file__).resolve().parents[1] / "data" / "sites"
TZ = "Asia/Kolkata"
WEATHER_VARS = {
    "shortwave_radiation": "ghi",
    "direct_normal_irradiance": "dni",
    "diffuse_radiation": "dhi",
    "temperature_2m": "temp_air",
    "wind_speed_10m": "wind_speed",
    "precipitation": "precip_mm",
}
AIR_VARS = {"pm2_5": "pm2_5", "pm10": "pm10", "dust": "dust"}


def _get(url: str, params: dict) -> dict:
    resp = httpx.get(url, params=params, timeout=60)
    resp.raise_for_status()
    return resp.json()


def _index(year: int) -> pd.DatetimeIndex:
    return pd.date_range(f"{year}-01-01 00:00", f"{year}-12-31 23:00", freq="h")


def fetch_weather(lat: float, lon: float, year: int) -> pd.DataFrame:
    body = _get("https://archive-api.open-meteo.com/v1/archive", {
        "latitude": lat, "longitude": lon, "start_date": f"{year}-01-01", "end_date": f"{year}-12-31",
        "hourly": ",".join(WEATHER_VARS), "timezone": TZ, "wind_speed_unit": "ms",
    })
    h = body["hourly"]
    df = pd.DataFrame({new: h[old] for old, new in WEATHER_VARS.items()}, index=pd.to_datetime(h["time"]))
    return df.reindex(_index(year))


def fetch_weather_nasa(lat: float, lon: float, year: int) -> pd.DataFrame:
    params = {"parameters": "ALLSKY_SFC_SW_DWN,ALLSKY_SFC_SW_DNI,ALLSKY_SFC_SW_DIFF,T2M,WS10M,PRECTOTCORR",
              "community": "RE", "latitude": lat, "longitude": lon, "start": f"{year}0101",
              "end": f"{year}1231", "format": "JSON", "time-standard": "LST"}
    p = _get("https://power.larc.nasa.gov/api/temporal/hourly/point", params)["properties"]["parameter"]
    names = {"ALLSKY_SFC_SW_DWN": "ghi", "ALLSKY_SFC_SW_DNI": "dni", "ALLSKY_SFC_SW_DIFF": "dhi",
             "T2M": "temp_air", "WS10M": "wind_speed", "PRECTOTCORR": "precip_mm"}
    df = pd.DataFrame({new: pd.Series(p[old]) for old, new in names.items()})
    df.index = pd.to_datetime(df.index, format="%Y%m%d%H")
    return df.replace(-999.0, float("nan")).reindex(_index(year))


def fetch_air(lat: float, lon: float, year: int) -> pd.DataFrame:
    body = _get("https://air-quality-api.open-meteo.com/v1/air-quality", {
        "latitude": lat, "longitude": lon, "start_date": f"{year}-01-01", "end_date": f"{year}-12-31",
        "hourly": ",".join(AIR_VARS), "timezone": TZ, "domains": "cams_global",
    })
    h = body["hourly"]
    df = pd.DataFrame({new: h[old] for old, new in AIR_VARS.items()}, index=pd.to_datetime(h["time"]))
    return df.reindex(_index(year))


def _fill(df: pd.DataFrame) -> pd.DataFrame:
    return df.astype(float).interpolate(limit_direction="both")


def _write(df: pd.DataFrame, path: Path, source: str) -> None:
    payload = {"source": source, "timezone": TZ, "time": [t.strftime("%Y-%m-%dT%H:%M") for t in df.index]}
    payload.update({c: [round(float(v), 3) for v in df[c]] for c in df.columns})
    path.write_text(json.dumps(payload, separators=(",", ":")))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int, default=2024)
    args = ap.parse_args()
    for site_dir in sorted(p for p in DATA.iterdir() if (p / "site.json").exists()):
        site = json.loads((site_dir / "site.json").read_text())
        lat, lon = site["latitude"], site["longitude"]
        try:
            weather, wsrc = fetch_weather(lat, lon, args.year), "Open-Meteo Historical Weather API (ERA5)"
        except httpx.HTTPError as exc:
            print(f"{site_dir.name}: Open-Meteo failed ({exc}); using NASA POWER")
            weather, wsrc = fetch_weather_nasa(lat, lon, args.year), "NASA POWER hourly API"
        air = fetch_air(lat, lon, args.year)
        print(f"{site_dir.name}: weather gaps {int(weather.isna().sum().sum())}, "
              f"air gaps {int(air.isna().sum().sum())} (interpolated)")
        _write(_fill(weather), site_dir / f"weather_{args.year}.json", wsrc)
        _write(_fill(air), site_dir / f"airq_{args.year}.json",
               "Open-Meteo Air Quality API (CAMS global atmospheric composition forecasts)")


if __name__ == "__main__":
    main()
