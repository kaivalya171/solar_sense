"""Hand-calculated bills (Requirement 4.1). Hourly series start at 00:00 on the 1st; April = 720 hours."""

import pytest

from app.core.billing.engine import TariffVariant, compute_bill
from app.core.billing.rules import select_rules
from app.core.data.tariff_book import get_tariff_book
from app.core.models import PVSystem, SiteProfileInput, YearMonth, validate_profile

APRIL = YearMonth(year=2024, month=4)
H = 720


def profile(**over):
    base = dict(discom="JVVNL", category="DS", sanctioned_kw=5, contract_demand_kva=None, metering_type="net",
                monthly_units=[300] * 12, pv=PVSystem(kwp=3, tilt_deg=25, azimuth_deg=180))
    base.update(over)
    return validate_profile(SiteProfileInput(**base), site_id="g", data_site_id="jaipur_home")


def series(**at: float) -> list[float]:
    s = [0.0] * H
    for key, v in at.items():
        s[int(key[1:])] = v
    return s


def bill(p, imp, exp=None, **kw):
    return compute_bill(select_rules(p, get_tariff_book()), p, APRIL, imp, exp or [0.0] * H, **kw)


def lines(b):
    out = {}
    for line in b.lines:
        out[line.kind] = out.get(line.kind, 0.0) + line.amount_inr
    return out


def test_domestic_slab_boundary():
    b = bill(profile(), series(h2=300))
    got = lines(b)
    assert b.billed_units == 300
    assert got["fixed"] == pytest.approx(500.0)
    assert got["energy"] == pytest.approx(50 * 4.75 + 100 * 6.50 + 150 * 7.35)  # 1990
    assert got["tod"] == pytest.approx(0.0)
    assert got["duty"] == pytest.approx(120.0) and got["other"] == pytest.approx(45.0)
    assert b.total_inr == pytest.approx(2655.0)
    assert lines(bill(profile(), series(h2=301)))["energy"] == pytest.approx(1990 + 7.65)


def test_tod_peak_and_solar_mix():
    b = bill(profile(), series(h12=100, h43=100))  # day 1 12:00 solar, day 2 19:00 peak
    got = lines(b)
    energy = 50 * 4.75 + 100 * 6.50 + 50 * 7.35  # 1255
    avg = energy / 200
    assert got["energy"] == pytest.approx(energy)
    assert got["tod"] == pytest.approx(-0.20 * avg * 100 + 0.10 * avg * 100)  # -62.75


def test_tod_variant_off():
    assert "tod" not in lines(bill(profile(), series(h12=100, h43=100), variant=TariffVariant(tod_enabled=False)))


@pytest.mark.parametrize(
    ("md", "demand", "excess"),
    [(45.0, 40 * 255.0, 5 * 255.0 * 2), (41.0, 41 * 255.0, None), (20.0, 30 * 255.0, None)],
)
def test_non_domestic_demand_and_excess(md, demand, excess):
    p = profile(discom="AVVNL", category="NDS", sanctioned_kw=50, contract_demand_kva=40)
    got = lines(bill(p, series(h2=1000), max_demand_kva=md))
    assert got["demand"] == pytest.approx(demand)
    assert got.get("excess_demand") == (pytest.approx(excess) if excess else None)


@pytest.mark.parametrize(
    ("metering", "imp", "billed", "credit"),
    [
        ("net", 100, 98, 0.0),  # 2 credited units netted, no surplus
        ("net", 1, 0, -1 * 3.14),  # 1 surplus unit settled at the export rate
        ("gross", 100, 100, -2 * 3.26),
        ("net_billing", 100, 100, -2 * 3.14),
    ],
)
def test_export_above_cap_under_each_metering_type(metering, imp, billed, credit):
    p = profile(sanctioned_kw=2, metering_type=metering)  # cap = 100% of 2 kW = 2 kWh per hour
    b = bill(p, series(h2=imp), series(h12=5))
    assert b.billed_units == pytest.approx(billed)
    export_line = next(x for x in b.lines if x.kind == "export_credit")
    assert export_line.quantity == pytest.approx(2.0)
    assert export_line.amount_inr == pytest.approx(credit)


def test_ideal_net_ignores_cap():
    p = profile(sanctioned_kw=2, metering_type="gross")
    b = bill(p, series(h2=100), series(h12=5), variant=TariffVariant(export_mode="ideal_net"))
    assert b.billed_units == pytest.approx(95)
