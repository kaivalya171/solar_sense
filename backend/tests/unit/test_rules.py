import pytest

from app.core.billing.rules import NoMatch, RuleSelection, select_rules
from app.core.data.tariff_book import get_tariff_book
from app.core.models import PVSystem, SiteProfileInput, validate_profile

PV = PVSystem(kwp=5, tilt_deg=25, azimuth_deg=180)


def profile(**over):
    base = dict(discom="AVVNL", category="NDS", sanctioned_kw=40, contract_demand_kva=35,
                metering_type="net", monthly_units=[4000] * 12, pv=PV)
    base.update(over)
    return validate_profile(SiteProfileInput(**base), site_id="t", data_site_id="ajmer_school")


@pytest.mark.parametrize(
    ("over", "category", "has_tod", "export"),
    [
        ({"discom": "JVVNL", "category": "DS", "sanctioned_kw": 5, "contract_demand_kva": None}, "DS", True, "net"),
        ({"discom": "AVVNL", "category": "DS", "sanctioned_kw": 3, "metering_type": "gross"}, "DS", True, "gross"),
        ({"discom": "AVVNL", "category": "NDS", "sanctioned_kw": 40}, "NDS", True, "net"),
        ({"discom": "JVVNL", "category": "NDS", "sanctioned_kw": 8, "contract_demand_kva": 8}, "NDS", False, "net"),
        ({"discom": "JVVNL", "category": "NDS", "sanctioned_kw": 10, "metering_type": "net_billing"}, "NDS", True,
         "net_billing"),
        ({"discom": "AVVNL", "category": "NDS", "sanctioned_kw": 9.9, "contract_demand_kva": 9}, "NDS", False, "net"),
    ],
)
def test_selection_for_profiles(over, category, has_tod, export):
    sel = select_rules(profile(**over), get_tariff_book())
    assert isinstance(sel, RuleSelection)
    assert sel.category.code == category
    assert (sel.tod is not None) == has_tod
    assert sel.export.body.metering_type == export
    assert len([r for r in sel.rules if r.kind == "export"]) == 1
    assert (sel.demand is not None) == (category == "NDS")


def test_unmatched_profile_names_fields():
    sel = select_rules(profile(sanctioned_kw=400, contract_demand_kva=300), get_tariff_book())
    assert isinstance(sel, NoMatch) and sel.failed_fields == ["sanctioned_kw"]


def test_endpoint_returns_citations(client):
    body = client.get("/tariff/rules", params={"site_id": "ajmer_school"}).json()
    assert body["matched"] and body["category"] == "NDS"
    assert all(r["citation"]["document"] for r in body["rules"])
