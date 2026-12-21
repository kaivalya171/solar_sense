"""Billing engine properties.

Property 1: Telescopic slab charge is correct and monotonic. Validates: Requirements 4.3, 4.7
Property 2: Bill integrity. Validates: Requirements 4.2, 4.8, 4.9
Property 3: ToD adjustment counts only in-window units. Validates: Requirements 4.4
Property 4: Excess-demand penalty appears exactly when demand exceeds tolerance. Validates: Requirements 4.5
Property 5: Export credit follows Metering_Type and never exceeds the cap. Validates: Requirements 4.6
"""

import math

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from app.core.billing.engine import compute_bill, slab_charge
from app.core.billing.rules import RuleSelection
from app.core.models import (
    Citation,
    DemandChargeRule,
    DemandRule,
    Duty,
    DutyRule,
    EnergyRule,
    ExportRule,
    ExportTariffRule,
    FixedCharge,
    FixedRule,
    PVSystem,
    SiteProfile,
    TariffCategory,
    ToDRule,
    YearMonth,
)
from tests.property.strategies import citations, slab_tables, tod_windows

CIT = Citation(document="Test order", clause="1", quote="q")
MONTH = YearMonth(year=2024, month=4)
units = st.floats(0, 5000, allow_nan=False)


def reference_slab_charge(slabs, u):
    total = 0.0
    for s in slabs:
        hi = math.inf if s.to_units is None else s.to_units
        if u > s.from_units:
            total += (min(u, hi) - s.from_units) * s.rate_inr_per_kwh
    return total


@st.composite
def setups(draw, with_tod=None, metering=None):
    days = draw(st.integers(1, 3))
    n = days * 24
    hourly = st.lists(st.floats(0, 20, allow_nan=False).map(lambda x: round(x, 3)), min_size=n, max_size=n)
    imp, exp = draw(hourly), draw(hourly)
    sanctioned = draw(st.floats(1, 100).map(lambda x: round(x, 1)))
    cd = draw(st.floats(1, 100).map(lambda x: round(x, 1)))
    mt = metering or draw(st.sampled_from(["net", "gross", "net_billing"]))
    rules = [
        FixedRule(rule_id="F", citation=draw(citations),
                  body=FixedCharge(basis=draw(st.sampled_from(["per_kw", "per_kva", "per_connection"])),
                                   rate_inr=draw(st.floats(0, 300)))),
        EnergyRule(rule_id="E", citation=draw(citations), body=draw(slab_tables())),
        DemandChargeRule(rule_id="D", citation=draw(citations),
                         body=DemandRule(rate_inr_per_kva=draw(st.floats(0, 400)),
                                         billing_floor_pct=draw(st.floats(0, 100)),
                                         excess_tolerance_pct=draw(st.floats(0, 20)),
                                         excess_multiplier=draw(st.floats(1, 3)))),
        ExportTariffRule(rule_id="X", citation=draw(citations),
                         body=ExportRule(metering_type=mt, export_rate_inr_per_kwh=draw(st.floats(0, 6)),
                                         cap_kind=draw(st.sampled_from(["pct_of_sanctioned", "kwh_per_month",
                                                                        "none"])),
                                         cap_value=draw(st.floats(0, 200)))),
        DutyRule(rule_id="U", citation=draw(citations),
                 body=Duty(basis=draw(st.sampled_from(["per_kwh", "percent_of_energy"])),
                           value=draw(st.floats(0, 5)))),
    ]
    if with_tod if with_tod is not None else draw(st.booleans()):
        rules.append(ToDRule(rule_id="T", citation=draw(citations), body=draw(tod_windows())))
    cat = TariffCategory(code="NDS", name="t", discoms=["AVVNL"], rules=rules)
    profile = SiteProfile(site_id="p", data_site_id="ajmer_school", discom="AVVNL", category="NDS",
                          sanctioned_kw=sanctioned, contract_demand_kva=cd, metering_type=mt,
                          monthly_units=[100.0] * 12, pv=PVSystem(kwp=5, tilt_deg=20, azimuth_deg=180),
                          confirmed=True)
    md = draw(st.floats(0, 150))
    return RuleSelection(category=cat, rules=rules), profile, imp, exp, md


# ---------------------------------------------------------------- Property 1


@given(slab_tables(), units, units)
def test_property_1_slab_charge_reference_and_monotonic(slabs, u1, u2):
    lo, hi = sorted((u1, u2))
    assert slab_charge(slabs, lo) == pytest.approx(reference_slab_charge(slabs, lo), rel=1e-9, abs=1e-9)
    assert slab_charge(slabs, lo) <= slab_charge(slabs, hi) + 1e-9


# ---------------------------------------------------------------- Property 2


@given(setups())
def test_property_2_bill_integrity(setup):
    rules, profile, imp, exp, md = setup
    b1 = compute_bill(rules, profile, MONTH, imp, exp, max_demand_kva=md)
    b2 = compute_bill(rules, profile, MONTH, imp, exp, max_demand_kva=md)
    assert b1 == b2
    assert b1.total_inr == pytest.approx(sum(line.amount_inr for line in b1.lines), abs=1e-9)
    by_id = {r.rule_id: r.citation for r in rules.rules}
    assert all(line.citation == by_id[line.rule_id] for line in b1.lines)


# ---------------------------------------------------------------- Property 3


def _tod_amount(bill):
    return sum(line.amount_inr for line in bill.lines if line.kind == "tod")


@given(setups(with_tod=True, metering="gross"), st.data())
def test_property_3_tod_counts_only_in_window_units(setup, data):
    rules, profile, imp, exp, md = setup
    bill = compute_bill(rules, profile, MONTH, imp, exp, max_demand_kva=md)
    energy = next(line.amount_inr for line in bill.lines if line.kind == "energy")
    avg = energy / bill.billed_units if bill.billed_units > 0 else 0.0
    expected = 0.0
    for w in rules.tod.body:
        in_window = sum(v for i, v in enumerate(imp) if w.contains(i % 24))
        expected += in_window * (avg * w.adjustment / 100 if w.adjustment_kind == "percent" else w.adjustment)
    assert _tod_amount(bill) == pytest.approx(expected, rel=1e-9, abs=1e-6)

    # moving import between two hours of the same window class leaves the adjustment unchanged
    window = rules.tod.body[0]
    hours = [i for i in range(len(imp)) if window.contains(i % 24)]
    assume(len(hours) >= 2)
    a, b = data.draw(st.sampled_from(hours)), data.draw(st.sampled_from(hours))
    assume(a != b)
    moved = list(imp)
    moved[b] += moved[a]
    moved[a] = 0.0
    assume(all(not other.contains(a % 24) and not other.contains(b % 24) for other in rules.tod.body[1:]))
    after = compute_bill(rules, profile, MONTH, moved, exp, max_demand_kva=md)
    assert _tod_amount(after) == pytest.approx(_tod_amount(bill), rel=1e-9, abs=1e-6)


# ---------------------------------------------------------------- Property 4


@given(setups())
def test_property_4_excess_demand_iff_above_tolerance(setup):
    rules, profile, imp, exp, md = setup
    bill = compute_bill(rules, profile, MONTH, imp, exp, max_demand_kva=md)
    d = rules.demand.body
    has_penalty = any(line.kind == "excess_demand" for line in bill.lines)
    assert has_penalty == (md > profile.contract_demand_kva * (1 + d.excess_tolerance_pct / 100))


# ---------------------------------------------------------------- Property 5


@given(setups())
def test_property_5_export_credit_follows_metering_and_cap(setup):
    rules, profile, imp, exp, md = setup
    bill = compute_bill(rules, profile, MONTH, imp, exp, max_demand_kva=md)
    x = rules.export.body
    lines = [line for line in bill.lines if line.kind == "export_credit"]
    if sum(exp) == 0:
        assert not lines
        return
    (line,) = lines
    if x.cap_kind == "pct_of_sanctioned":
        cap = profile.sanctioned_kw * x.cap_value / 100 * len(exp)
    elif x.cap_kind == "kwh_per_month":
        cap = x.cap_value
    else:
        cap = math.inf
    assert line.quantity <= min(cap, sum(exp)) + 1e-9
    credited = line.quantity
    if x.metering_type == "net":
        assert bill.billed_units == pytest.approx(max(sum(imp) - credited, 0.0), abs=1e-9)
        assert line.amount_inr == pytest.approx(-max(credited - sum(imp), 0.0) * x.export_rate_inr_per_kwh,
                                                abs=1e-6)
    else:
        assert bill.billed_units == pytest.approx(sum(imp), abs=1e-9)
        assert line.amount_inr == pytest.approx(-credited * x.export_rate_inr_per_kwh, abs=1e-6)
