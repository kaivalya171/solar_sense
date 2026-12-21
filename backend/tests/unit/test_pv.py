import numpy as np
import pandas as pd
import pvlib
import pytest

from app.config import get_settings
from app.core.data.assumptions import get_register
from app.core.data.profile_store import MemoryProfileStore
from app.core.data.sites import SiteRegistry
from app.core.models import PVSystem
from app.core.pv.soiling import UG_TO_G, soiling_ratio
from app.core.pv.yield_sim import ac_from_poa, simulate

PV = PVSystem(kwp=10, tilt_deg=22, azimuth_deg=180)


@pytest.fixture(scope="module")
def registry():
    return SiteRegistry(get_settings().data_dir, MemoryProfileStore())


@pytest.mark.parametrize("site", ["jaipur_home", "ajmer_school"])
def test_annual_specific_yield_in_band(registry, site):
    y, p = registry.get_year(site), registry.get_profile(site)
    r = simulate(y.frame, y.latitude, y.longitude, p.pv)
    lo, hi = get_register().value("specific_yield_band_kwh_per_kwp")
    assert lo <= r.clean_kwh.sum() / p.pv.kwp <= hi
    assert len(r.clean_kwh) == 8784 and (r.clean_kwh >= 0).all()
    night = r.clean_kwh[r.clean_kwh.index.hour.isin([0, 1, 2, 3, 23])]
    assert night.sum() == 0


def test_hotter_hour_yields_less_at_equal_irradiance():
    idx = pd.date_range("2024-05-01 12:00", periods=2, freq="h", tz="Asia/Kolkata")
    ac = ac_from_poa(pd.Series([900.0, 900.0], idx), pd.Series([20.0, 45.0], idx), pd.Series([2.0, 2.0], idx), PV)
    assert ac.iloc[1] < ac.iloc[0]


def _frame(hours=240, rain=None, pm25=40.0, pm10=120.0):
    idx = pd.date_range("2024-04-01", periods=hours, freq="h", tz="Asia/Kolkata")
    return pd.DataFrame({"precip_mm": rain if rain is not None else np.zeros(hours),
                         "pm2_5": pm25, "pm10": pm10}, index=idx)


def test_unit_conversion_matches_pvlib_hsu_without_rain():
    f = _frame()
    ours = soiling_ratio(f, PV, [], threshold_mm=5, accum_period_h=24)
    ref = pvlib.soiling.hsu(rainfall=f["precip_mm"], cleaning_threshold=5, surface_tilt=PV.tilt_deg,
                            pm2_5=f["pm2_5"] * UG_TO_G, pm10=f["pm10"] * UG_TO_G,
                            rain_accum_period=pd.Timedelta(hours=24))
    np.testing.assert_allclose(ours.to_numpy(), ref.to_numpy(), rtol=1e-9)
    assert ours.iloc[-1] < 0.99  # ten dusty days reduce transmission


def test_reset_after_heavy_rain():
    rain = np.zeros(240)
    rain[150] = 12.0
    sr = soiling_ratio(_frame(rain=rain), PV, [], threshold_mm=5, accum_period_h=24)
    assert sr.iloc[149] < 1 and sr.iloc[150] == 1.0
    assert sr.iloc[151] > sr.iloc[149]


def test_reset_at_cleaning_hour():
    f = _frame()
    sr = soiling_ratio(f, PV, [f.index[200].to_pydatetime()], threshold_mm=5, accum_period_h=24)
    assert sr.iloc[200] == 1.0 and sr.iloc[199] < 1.0


def test_yield_endpoint(client):
    body = client.get("/sim/yield", params={"site_id": "ajmer_school"}).json()
    assert len(body["monthly"]) == 12
    assert all(m["soiled_kwh"] <= m["clean_kwh"] for m in body["monthly"])
    assert body["annual_soiled_kwh"] < body["annual_clean_kwh"]
    assert len(body["attribution"]) == 2
