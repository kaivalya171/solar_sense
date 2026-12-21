import json
import math

import pytest

from app.config import get_settings

SITES = ["jaipur_home", "ajmer_school"]
WEATHER = ["ghi", "dni", "dhi", "temp_air", "wind_speed", "precip_mm"]
AIR = ["pm2_5", "pm10", "dust"]


@pytest.mark.parametrize("site", SITES)
@pytest.mark.parametrize(("file", "variables"), [("weather_2024.json", WEATHER), ("airq_2024.json", AIR)])
def test_full_year_hourly_without_gaps(site, file, variables):
    body = json.loads((get_settings().data_dir / "sites" / site / file).read_text())
    assert len(body["time"]) == 8784  # 2024 is a leap year
    assert body["time"][0] == "2024-01-01T00:00" and body["time"][-1] == "2024-12-31T23:00"
    assert body["source"]
    for var in variables:
        values = body[var]
        assert len(values) == 8784, var
        assert all(v is not None and not math.isnan(v) for v in values), var
        assert min(values) >= 0 or var == "temp_air", var


@pytest.mark.parametrize("site", SITES)
def test_site_metadata(site):
    meta = json.loads((get_settings().data_dir / "sites" / site / "site.json").read_text())
    assert meta["site_id"] == site
    assert meta["profile"]["discom"] == {"jaipur_home": "JVVNL", "ajmer_school": "AVVNL"}[site]
