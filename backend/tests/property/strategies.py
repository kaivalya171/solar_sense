"""Shared Hypothesis strategies for SolarSense domain objects."""

from hypothesis import strategies as st

from app.core.models import (
    Citation,
    Conditions,
    DemandChargeRule,
    DemandRule,
    Duty,
    DutyRule,
    EnergyRule,
    ExportRule,
    ExportTariffRule,
    FixedCharge,
    FixedRule,
    OtherCharge,
    OtherRule,
    Slab,
    TariffBook,
    TariffCategory,
    ToDRule,
    ToDWindow,
)

money = st.floats(0, 50, allow_nan=False).map(lambda x: round(x, 2))
text = st.text(st.characters(codec="utf-8", exclude_categories=("Cs",)), min_size=1, max_size=20)

citations = st.builds(Citation, document=text, clause=text, page=st.none() | st.integers(1, 400), quote=text,
                      verified=st.booleans(), url=st.none() | st.just("https://rerc.rajasthan.gov.in/"))


@st.composite
def slab_tables(draw, max_slabs: int = 5) -> list[Slab]:
    n = draw(st.integers(1, max_slabs))
    widths = draw(st.lists(st.integers(1, 400), min_size=n - 1, max_size=n - 1))
    rates = draw(st.lists(st.floats(0.5, 15).map(lambda x: round(x, 2)), min_size=n, max_size=n))
    slabs, start = [], 0.0
    for i in range(n):
        end = start + widths[i] if i < n - 1 else None
        slabs.append(Slab(from_units=start, to_units=end, rate_inr_per_kwh=rates[i]))
        start = end if end is not None else start
    return slabs


@st.composite
def tod_windows(draw) -> list[ToDWindow]:
    out = []
    for label in draw(st.lists(st.sampled_from(["peak", "solar"]), min_size=1, max_size=2, unique=True)):
        start = draw(st.integers(0, 22))
        end = draw(st.integers(start + 1, min(24, start + 8)))
        out.append(ToDWindow(label=label, start_hour=start, end_hour=end,
                             adjustment_kind=draw(st.sampled_from(["percent", "absolute"])),
                             adjustment=draw(st.floats(-30, 30).map(lambda x: round(x, 2)))))
    # keep windows disjoint
    if len(out) == 2 and set(range(out[0].start_hour, out[0].end_hour)) & set(range(out[1].start_hour, out[1].end_hour)):
        out = out[:1]
    return out


conditions = st.builds(
    Conditions,
    discoms=st.none() | st.lists(st.sampled_from(["JVVNL", "AVVNL"]), min_size=1, max_size=2, unique=True),
    categories=st.none(),
    min_sanctioned_kw=st.none() | st.floats(0, 50).map(lambda x: round(x, 1)),
    max_sanctioned_kw=st.none(),
    min_contract_demand_kva=st.none(),
    max_contract_demand_kva=st.none(),
    metering_types=st.none(),
)


def _rule(draw, rid: str):
    kind = draw(st.sampled_from(["fixed", "energy", "tod", "demand", "export", "duty", "other"]))
    common = dict(rule_id=rid, description=draw(text), applies_when=draw(conditions), citation=draw(citations))
    if kind == "fixed":
        return FixedRule(body=FixedCharge(basis=draw(st.sampled_from(["per_kw", "per_kva", "per_connection"])),
                                          rate_inr=draw(money)), **common)
    if kind == "energy":
        return EnergyRule(body=draw(slab_tables()), **common)
    if kind == "tod":
        return ToDRule(body=draw(tod_windows()), **common)
    if kind == "demand":
        return DemandChargeRule(body=DemandRule(rate_inr_per_kva=draw(money), billing_floor_pct=draw(money),
                                                excess_tolerance_pct=draw(money), excess_multiplier=draw(money)),
                                **common)
    if kind == "export":
        return ExportTariffRule(body=ExportRule(metering_type=draw(st.sampled_from(["net", "gross", "net_billing"])),
                                                export_rate_inr_per_kwh=draw(money),
                                                cap_kind=draw(st.sampled_from(["pct_of_sanctioned", "kwh_per_month",
                                                                               "none"])),
                                                cap_value=draw(money)), **common)
    if kind == "duty":
        return DutyRule(body=Duty(basis=draw(st.sampled_from(["percent_of_energy", "per_kwh"])), value=draw(money)),
                        **common)
    return OtherRule(body=OtherCharge(description=draw(text), rate_inr_per_kwh=draw(money)), **common)


@st.composite
def tariff_books(draw) -> TariffBook:
    cats, n = [], 0
    for code in draw(st.lists(st.sampled_from(["DS", "NDS", "X1"]), min_size=1, max_size=3, unique=True)):
        rules = []
        for _ in range(draw(st.integers(1, 6))):
            n += 1
            rules.append(_rule(draw, f"R{n}"))
        cats.append(TariffCategory(code=code, name=draw(text),
                                   discoms=draw(st.lists(st.sampled_from(["JVVNL", "AVVNL"]), min_size=1,
                                                         max_size=2, unique=True)),
                                   applies_when=Conditions(categories=[code]), rules=rules))
    return TariffBook(version=draw(text), order=draw(citations), categories=cats)
