"""Soiling properties.

Property 9: Soiling ratio bounds and soiled energy ordering. Validates: Requirements 5.6, 5.7
Property 10: Soiling resets on rain and cleaning. Validates: Requirements 5.4, 5.5
"""

import numpy as np
import pandas as pd
from hypothesis import given
from hypothesis import strategies as st

from app.core.models import PVSystem
from app.core.pv.soiling import SR_MIN, rain_reset_mask, soiling_ratio


@st.composite
def soiling_inputs(draw):
    n = draw(st.integers(1, 400))
    pm25 = draw(st.lists(st.floats(0, 500), min_size=n, max_size=n))
    extra = draw(st.lists(st.floats(0, 2000), min_size=n, max_size=n))
    rain = draw(st.lists(st.one_of(st.just(0.0), st.floats(0, 30)), min_size=n, max_size=n))
    idx = pd.date_range("2024-03-01", periods=n, freq="h", tz="Asia/Kolkata")
    frame = pd.DataFrame({"pm2_5": pm25, "pm10": np.add(pm25, extra), "precip_mm": rain}, index=idx)
    tilt = draw(st.floats(0, 60))
    cleaning = draw(st.lists(st.integers(0, n - 1), max_size=5, unique=True))
    threshold = draw(st.floats(0.5, 20))
    period = draw(st.integers(1, 24))
    initial = draw(st.floats(0, 50))
    return frame, PVSystem(kwp=5, tilt_deg=tilt, azimuth_deg=180), cleaning, threshold, period, initial


@given(soiling_inputs(), st.data())
def test_property_9_bounds_and_ordering(inp, data):
    frame, pv, cleaning, threshold, period, initial = inp
    sr = soiling_ratio(frame, pv, [frame.index[i] for i in cleaning], threshold, period,
                       initial_mass_g_m2=initial)
    assert ((sr >= SR_MIN) & (sr <= 1.0)).all()
    clean = np.asarray(data.draw(st.lists(st.floats(0, 100), min_size=len(sr), max_size=len(sr))))
    assert (clean * sr.to_numpy() <= clean + 1e-12).all()


@given(soiling_inputs())
def test_property_10_resets_on_rain_and_cleaning(inp):
    frame, pv, cleaning, threshold, period, initial = inp
    sr = soiling_ratio(frame, pv, [frame.index[i] for i in cleaning], threshold, period,
                       initial_mass_g_m2=initial)
    for i in cleaning:
        assert sr.iloc[i] == 1.0
    rainy = rain_reset_mask(frame["precip_mm"], threshold, period)
    assert (sr[rainy] == 1.0).all()
