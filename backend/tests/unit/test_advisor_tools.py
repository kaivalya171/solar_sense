import pytest

from app.core.advisor.usage_insights import usage_insights
from app.core.advisor.what_if import WhatIfChanges, what_if


def test_battery_what_if_reports_three_differences(app):
    w = what_if(app.state.services, "ajmer_school", WhatIfChanges(battery_kwh=5))
    assert w.description == "a 5 kWh battery"
    for field in ("delta_annual_cost_inr", "delta_annual_import_kwh", "delta_peak_kva"):
        assert isinstance(getattr(w, field), float)
    assert w.battery_wear_cost_inr_per_kwh is not None
    assert w.delta_annual_cost_inr <= 0  # the optimiser only cycles when it pays, including wear


def test_more_panels_cut_cost_and_import(app):
    w = what_if(app.state.services, "jaipur_home", WhatIfChanges(pv_kwp=5))
    assert w.delta_annual_cost_inr < 0 and w.delta_annual_import_kwh < 0
    assert w.annual_solar_after_kwh > w.annual_solar_before_kwh


def test_cleaning_frequency_and_shift_and_validation(app):
    svc = app.state.services
    assert what_if(svc, "ajmer_school", WhatIfChanges(cleaning_every_days=7)).delta_annual_cost_inr < 0
    w = what_if(svc, "ajmer_school", WhatIfChanges(shift_jobs={"borewell_pump": 11}))
    assert w.delta_annual_cost_inr < 0
    with pytest.raises(ValueError):
        what_if(svc, "ajmer_school", WhatIfChanges(shift_jobs={"borewell_pump": 23}))


def test_usage_insights_for_jaipur(app):
    u = usage_insights(app.state.services, "jaipur_home")
    may = next(m for m in u["months"] if m["month"] == "May")
    assert may["billed_units"] == 620 and "slab 5" in may["slab_reached"]
    assert u["highest_bill_month"] in {"May", "June"}
    assert u["peak_window"] == "18:00-22:00"
    assert u["shiftable_jobs"] and all(j["annual_saving_inr"] > 0 for j in u["shiftable_jobs"][:1])
