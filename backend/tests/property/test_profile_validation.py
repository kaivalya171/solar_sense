"""Property 8: Profile validation names exactly the invalid fields. Validates: Requirements 2.4"""

from hypothesis import given
from hypothesis import strategies as st

from app.core.models import PVSystem, SiteProfileInput, profile_defects

PV = PVSystem(kwp=5, tilt_deg=25, azimuth_deg=180)

# defect name -> (field it breaks, how to apply it to the input dict)
DEFECTS = {
    "no_discom": ("discom", lambda d: d.update(discom=None)),
    "bad_discom": ("discom", lambda d: d.update(discom="JdVVNL")),
    "no_category": ("category", lambda d: d.update(category=None)),
    "no_sanctioned": ("sanctioned_kw", lambda d: d.update(sanctioned_kw=None)),
    "zero_sanctioned": ("sanctioned_kw", lambda d: d.update(sanctioned_kw=0.0)),
    "neg_sanctioned": ("sanctioned_kw", lambda d: d.update(sanctioned_kw=-3.0)),
    "no_metering": ("metering_type", lambda d: d.update(metering_type=None)),
    "no_units": ("monthly_units", lambda d: d.update(monthly_units=None)),
    "short_units": ("monthly_units", lambda d: d.update(monthly_units=[100.0] * 7)),
    "neg_cd": ("contract_demand_kva", lambda d: d.update(contract_demand_kva=-1.0)),
    "no_pv": ("pv", lambda d: d.update(pv=None)),
}

# Defects that break the same field are mutually exclusive; keep one per field.
by_field: dict[str, list[str]] = {}
for name, (field, _) in DEFECTS.items():
    by_field.setdefault(field, []).append(name)


@st.composite
def defect_sets(draw):
    chosen = []
    for _field, names in by_field.items():
        pick = draw(st.sampled_from([None, *names]))
        if pick:
            chosen.append(pick)
    return chosen


valid_base = st.fixed_dictionaries({
    "discom": st.sampled_from(["JVVNL", "AVVNL"]),
    "category": st.sampled_from(["DS", "NDS"]),
    "sanctioned_kw": st.floats(0.5, 500),
    "contract_demand_kva": st.floats(0.5, 500),
    "metering_type": st.sampled_from(["net", "gross", "net_billing"]),
    "monthly_units": st.lists(st.floats(0, 1e5), min_size=12, max_size=12),
})


@given(valid_base, defect_sets())
def test_reported_fields_equal_defective_fields(base, defects):
    data = dict(base, pv=PV)
    for name in defects:
        DEFECTS[name][1](data)
    expected = {DEFECTS[name][0] for name in defects}
    got = profile_defects(SiteProfileInput(**data))
    assert set(got) == expected
    assert all(reason for reason in got.values())


@given(valid_base)
def test_non_domestic_without_contract_demand_is_named(base):
    data = dict(base, pv=PV, category="NDS", contract_demand_kva=None)
    assert set(profile_defects(SiteProfileInput(**data))) == {"contract_demand_kva"}


@given(valid_base)
def test_domestic_without_contract_demand_is_valid(base):
    data = dict(base, pv=PV, category="DS", contract_demand_kva=None)
    assert profile_defects(SiteProfileInput(**data)) == {}
