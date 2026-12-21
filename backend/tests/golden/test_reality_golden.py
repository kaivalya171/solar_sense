"""Golden Reality snapshots per Demo_Site (Requirements 6.1–6.4, 13.1, 13.2).

Regenerate the expected values when the stored data year, Demo_Site profiles, tariff file or
assumptions change (see design Revalidation triggers).
"""

import pytest

from app.config import get_settings
from app.core.data.assumptions import get_register
from app.core.data.profile_store import MemoryProfileStore
from app.core.data.sites import SiteRegistry
from app.core.pv.service import site_yield
from app.core.reality.impact import co2_avoided_t, impact
from app.core.reality.service import site_reality

GOLDEN = {  # INR per year, rounded
    "jaipur_home": {"N0": 41739, "N5": 31350},
    "ajmer_school": {"N0": 546024, "N5": 440324},
}


@pytest.fixture(scope="module")
def registry():
    return SiteRegistry(get_settings().data_dir, MemoryProfileStore())


@pytest.mark.parametrize("site", list(GOLDEN))
def test_snapshot(registry, site):
    r = site_reality(registry, site)
    assert round(r.levels["N0"]) == GOLDEN[site]["N0"]
    assert round(r.levels["N5"]) == GOLDEN[site]["N5"]


@pytest.mark.parametrize("site", list(GOLDEN))
def test_naive_formula_and_factor_order(registry, site):
    r = site_reality(registry, site)
    p = registry.get_profile(site)
    assert r.naive_estimate_inr == pytest.approx(
        p.pv.kwp * get_register().value("naive_specific_yield_kwh_per_kwp") * r.r_avg)
    assert [f["key"] for f in r.factors] == ["losses", "soiling", "slab", "tod", "export"]
    assert abs(sum(f["amount_inr"] for f in r.factors) - (r.naive_estimate_inr - r.real_savings_inr)) <= 1
    assert r.levels["N1"] == pytest.approx(site_yield(registry, site).clean_kwh.sum() * r.r_avg)


def test_co2_formula():
    assert co2_avoided_t(10.0, 0.71) == pytest.approx(7.1)


def test_impact_figures(registry):
    r = site_reality(registry, "ajmer_school")
    i = impact(r)
    pv_total = float(r.flows.pv.sum())
    assert i.annual_on_site_solar_kwh + i.annual_export_kwh == pytest.approx(pv_total)
    assert i.co2_avoided_t == pytest.approx(i.annual_import_reduction_mwh * i.emission_factor_t_per_mwh)


def test_endpoints(client):
    body = client.get("/reality", params={"site_id": "ajmer_school"}).json()
    assert len(body["factors"]) == 5 and len(body["monthly"]) == 12 and body["assumption_keys"]
    imp = client.get("/impact", params={"site_id": "ajmer_school"}).json()
    assert {"annual_on_site_solar_kwh", "annual_export_kwh", "co2_avoided_t", "emission_factor_t_per_mwh"} <= set(imp)


def test_monthly_bill_endpoint(client):
    with_solar = client.get("/bill/monthly", params={"site_id": "ajmer_school", "month": 5}).json()
    without = client.get("/bill/monthly", params={"site_id": "ajmer_school", "month": 5,
                                                  "with_solar": False}).json()
    assert with_solar["total_inr"] < without["total_inr"]
    assert abs(sum(line["amount_inr"] for line in with_solar["lines"]) - with_solar["total_inr"]) < 1e-6
    assert client.get("/bill/monthly", params={"site_id": "ajmer_school", "month": 13}).status_code == 422
