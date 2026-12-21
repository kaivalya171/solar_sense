"""Property 11: Waterfall factors telescope to the gap. Validates: Requirements 6.4"""

import numpy as np
import pandas as pd
from hypothesis import given
from hypothesis import strategies as st

from app.core.models import PVSystem, SiteProfile
from app.core.pv.yield_sim import YieldResult
from app.core.reality.waterfall import reality

INDEX = pd.date_range("2024-01-01", "2024-12-31 23:00", freq="h", tz="Asia/Kolkata")
DAYLIGHT = np.clip(np.sin((np.asarray(INDEX.hour) - 6) / 12 * np.pi), 0, None)


@given(
    category=st.sampled_from(["DS", "NDS"]),
    metering=st.sampled_from(["net", "gross", "net_billing"]),
    kwp=st.floats(0.5, 60),
    units=st.lists(st.floats(200, 9000), min_size=12, max_size=12),
    soil=st.floats(0.66, 1.0),
    scale=st.floats(0.3, 1.2),
)
def test_property_11_factors_sum_to_gap(category, metering, kwp, units, soil, scale):
    p = SiteProfile(site_id="w", data_site_id="ajmer_school", discom="AVVNL", category=category,
                    sanctioned_kw=max(kwp, 15.0), contract_demand_kva=max(kwp, 15.0), metering_type=metering,
                    monthly_units=units, pv=PVSystem(kwp=kwp, tilt_deg=20, azimuth_deg=180), confirmed=True)
    clean = pd.Series(DAYLIGHT * kwp * 0.8 * scale, index=INDEX)
    ratio = pd.Series(soil, index=INDEX)
    r = reality(p, INDEX, YieldResult(clean, ratio, clean * ratio))
    total = sum(f["amount_inr"] for f in r.factors)
    assert abs(total - (r.naive_estimate_inr - r.real_savings_inr)) <= 1.0
