"""Property 12: Load profile matches billed units. Validates: Requirements 6.5"""

import pandas as pd
from hypothesis import assume, given
from hypothesis import strategies as st

from app.core.loadprofile.builder import ProfileInconsistent, build_load
from app.core.models import Job, PVSystem, SiteProfile

INDEX = pd.date_range("2024-01-01", "2024-12-31 23:00", freq="h", tz="Asia/Kolkata")


@st.composite
def jobs(draw):
    out = []
    for i in range(draw(st.integers(0, 4))):
        ws = draw(st.integers(0, 20))
        we = draw(st.integers(ws + 1, 24))
        dur = draw(st.integers(1, we - ws))
        start = draw(st.integers(ws, we - dur))
        out.append(Job(job_id=f"j{i}", name="j", kw=draw(st.floats(0.1, 5)), duration_h=dur, window_start=ws,
                       window_end=we, usual_start=start))
    return out


@given(st.lists(st.floats(0, 20000), min_size=12, max_size=12), jobs(), st.sampled_from(["DS", "NDS"]))
def test_property_12_monthly_units_matched(units, js, category):
    p = SiteProfile(site_id="p", data_site_id="ajmer_school", discom="AVVNL", category=category, sanctioned_kw=10,
                    contract_demand_kva=10, metering_type="net", monthly_units=units, jobs=js,
                    pv=PVSystem(kwp=3, tilt_deg=20, azimuth_deg=180), confirmed=True)
    try:
        load = build_load(p, INDEX)
    except ProfileInconsistent:
        assume(False)
    monthly = load.total_kwh.groupby(INDEX.month).sum()
    for m in range(1, 13):
        assert abs(monthly[m] - units[m - 1]) <= 0.01 * units[m - 1] + 1e-6
