import pytest

from app.core.billing.engine import export_rate, hourly_export_cap_kwh, marginal_rate
from app.core.billing.rules import select_rules
from app.core.data.tariff_book import get_tariff_book
from app.core.models import PVSystem, SiteProfileInput, validate_profile


def sel(**over):
    base = dict(discom="JVVNL", category="DS", sanctioned_kw=5, metering_type="net", monthly_units=[300] * 12,
                pv=PVSystem(kwp=3, tilt_deg=25, azimuth_deg=180))
    base.update(over)
    p = validate_profile(SiteProfileInput(**base), site_id="r", data_site_id="jaipur_home")
    return select_rules(p, get_tariff_book()), p


@pytest.mark.parametrize(
    ("mtd", "hour", "expected"),
    [
        (0, 3, 4.75),  # first slab, normal hour
        (49.9, 3, 4.75),
        (50, 3, 6.50),  # slab boundary: the 51st unit pays slab 2
        (299, 12, 7.35 * 0.8),  # solar window rebate
        (300, 19, 7.65 * 1.1),  # peak surcharge
        (300, 17, 7.65),  # 17:00 is outside both windows (solar ends at 17, peak starts at 18)
        (10_000, 21, 7.95 * 1.1),
    ],
)
def test_marginal_rate(mtd, hour, expected):
    rules, _ = sel()
    assert marginal_rate(rules, mtd, hour) == pytest.approx(expected)


def test_export_rate_by_metering_type():
    rules, _ = sel(metering_type="net")
    assert export_rate(rules, 200, 12) == pytest.approx(7.35 * 0.8)  # offsets a solar-slot import unit
    rules, _ = sel(metering_type="gross")
    assert export_rate(rules, 200, 12) == pytest.approx(3.26)
    rules, p = sel(metering_type="net_billing")
    assert export_rate(rules, 200, 12) == pytest.approx(3.14)
    assert hourly_export_cap_kwh(rules.export.body, p) == pytest.approx(5.0)


def test_bill_endpoint(client):
    imp = [0.0] * 720
    imp[2] = 300.0
    body = client.post("/bill/compute", json={"site_id": "jaipur_home", "month": {"year": 2024, "month": 4},
                                              "hourly_import": imp, "hourly_export": [0.0] * 720}).json()
    assert body["total_inr"] == pytest.approx(500 + 1990 + 120 + 45)
    assert all(line["citation"]["document"] for line in body["lines"])


def test_bill_endpoint_rejects_uneven_series(client):
    resp = client.post("/bill/compute", json={"site_id": "jaipur_home", "month": {"year": 2024, "month": 4},
                                              "hourly_import": [1.0] * 30, "hourly_export": [0.0] * 30})
    assert resp.status_code == 422
