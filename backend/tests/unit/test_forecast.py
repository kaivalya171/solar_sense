from datetime import date

import httpx
import pytest

from app.config import get_settings
from app.core.data.profile_store import MemoryProfileStore
from app.core.data.sites import SiteRegistry
from app.core.data.weather_client import STORED_NOTICE, WeatherClient
from app.core.forecast.cleaning import cleaning_advice
from app.core.forecast.tomorrow import tomorrow
from app.core.reality.service import site_reality


@pytest.fixture(scope="module")
def registry():
    return SiteRegistry(get_settings().data_dir, MemoryProfileStore())


@pytest.fixture(scope="module")
def value(registry):
    r = site_reality(registry, "ajmer_school")
    return r.real_savings_inr / float(r.flows.pv.sum())


def test_dusty_dry_season_recommends_cleaning(registry, value):
    f = tomorrow(registry, "ajmer_school", date(2024, 5, 20), WeatherClient(False), value)
    c = f.cleaning
    assert not c.no_cleaning and c.recommended_day is not None
    assert c.recovered_value_inr > c.cleaning_cost_inr and c.recovered_kwh > 0
    assert len(f.hourly_kwh) == 24 and sum(f.hourly_kwh) < sum(f.hourly_clean_kwh)
    assert f.soiling_ratio < 1.0
    assert f.to_json()["cleaning"]["recommended_day"] == f"2024-05-{20 + c.recommended_day:02d}"


def test_monsoon_cleaning_does_not_pay(registry, value):
    c = tomorrow(registry, "ajmer_school", date(2024, 8, 10), WeatherClient(False), value).cleaning
    assert c.no_cleaning and c.recommended_day is None
    assert c.max_value_inr == max(c.values_inr.values())


def test_live_failure_marks_stored(registry, value):
    client = WeatherClient(True, transport=httpx.MockTransport(lambda r: httpx.Response(500)))
    f = tomorrow(registry, "ajmer_school", date(2024, 5, 20), client, value)
    assert f.source == "stored" and f.notice == STORED_NOTICE


def test_reference_rule_picks_earliest_profitable_day():
    base = [100.0] * 20
    cleaned = {d: [100.0] * (d - 1) + [100.0 + (2.0 if d >= 3 else 0.5)] * (21 - d) for d in range(1, 8)}
    advice = cleaning_advice(base, cleaned, value_per_kwh=10.0, cleaning_cost=200.0)
    assert advice.recommended_day == 3 and advice.recovered_kwh == pytest.approx(28.0)


def test_forecast_endpoint(client):
    body = client.get("/forecast", params={"site_id": "ajmer_school"}).json()
    assert body["source"] == "stored" and len(body["hourly_kwh"]) == 24 and body["attribution"]
    assert set(body["cleaning"]) >= {"no_cleaning", "recommended_day", "recovered_kwh", "cleaning_cost_inr"}
