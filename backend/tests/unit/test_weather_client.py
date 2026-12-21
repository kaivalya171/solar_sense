from datetime import date

import httpx
import pytest

from app.config import get_settings
from app.core.data.profile_store import MemoryProfileStore
from app.core.data.sites import SiteRegistry
from app.core.data.weather_client import STORED_NOTICE, WeatherClient

DAY = date(2026, 4, 16)


@pytest.fixture(scope="module")
def year():
    return SiteRegistry(get_settings().data_dir, MemoryProfileStore()).get_year("ajmer_school")


def _live_payload(request: httpx.Request) -> httpx.Response:
    times = [f"2026-04-16T{h:02d}:00" for h in range(24)]
    if "air-quality" in str(request.url):
        return httpx.Response(200, json={"hourly": {"time": times, "pm2_5": [30.0] * 24, "pm10": [80.0] * 24,
                                                    "dust": [5.0] * 24}})
    hourly = {"time": times, "shortwave_radiation": [500.0] * 24, "direct_normal_irradiance": [600.0] * 24,
              "diffuse_radiation": [100.0] * 24, "temperature_2m": [35.0] * 24, "wind_speed_10m": [2.0] * 24,
              "precipitation": [0.0] * 24}
    return httpx.Response(200, json={"hourly": hourly})


def test_stored_mode_returns_stored_day(year):
    r = WeatherClient(live=False).next_day(year, DAY)
    assert r.source == "stored" and r.notice is None and len(r.frame) == 24
    assert r.frame.index[0].strftime("%m-%d %H") == "04-16 00"


def test_live_mode_uses_live_data(year):
    r = WeatherClient(live=True, transport=httpx.MockTransport(_live_payload)).next_day(year, DAY)
    assert r.source == "live" and r.frame["ghi"].iloc[12] == 500.0 and r.frame["pm10"].iloc[0] == 80.0


def test_failing_source_falls_back(year):
    transport = httpx.MockTransport(lambda req: httpx.Response(503))
    r = WeatherClient(live=True, transport=transport).next_day(year, DAY)
    assert r.source == "stored" and r.notice == STORED_NOTICE and len(r.frame) == 24


def test_slow_source_falls_back(year):
    def slow(request):
        raise httpx.ReadTimeout("timed out", request=request)

    r = WeatherClient(live=True, timeout_s=0.01, transport=httpx.MockTransport(slow)).next_day(year, DAY)
    assert r.source == "stored" and r.notice == STORED_NOTICE
