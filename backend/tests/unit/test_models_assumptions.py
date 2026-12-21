import pytest
import yaml
from fastapi.testclient import TestClient

from app.config import get_settings
from app.core.models import (
    Battery,
    Job,
    ProfileInvalid,
    PVSystem,
    SiteProfileInput,
    validate_profile,
)
from app.main import create_app

PV = PVSystem(kwp=5, tilt_deg=25, azimuth_deg=180)


def _valid(**over) -> SiteProfileInput:
    base = dict(discom="AVVNL", category="NDS", sanctioned_kw=40, contract_demand_kva=35,
                metering_type="net", monthly_units=[4000] * 12, pv=PV)
    base.update(over)
    return SiteProfileInput(**base)


def test_valid_profile_is_confirmed():
    p = validate_profile(_valid(), site_id="s1", data_site_id="ajmer_school")
    assert p.confirmed and p.contract_demand_kva == 35


def test_domestic_contract_demand_defaults_to_sanctioned_load():
    p = validate_profile(_valid(category="DS", contract_demand_kva=None, sanctioned_kw=5),
                         site_id="s1", data_site_id="jaipur_home")
    assert p.contract_demand_kva == 5


def test_invalid_fields_are_named_with_reasons():
    with pytest.raises(ProfileInvalid) as exc:
        validate_profile(_valid(sanctioned_kw=0, contract_demand_kva=None, monthly_units=[1] * 11),
                         site_id="s", data_site_id="d")
    assert exc.value.fields == {
        "sanctioned_kw": "must be positive",
        "contract_demand_kva": "required for non-domestic categories",
        "monthly_units": "need 12 monthly values",
    }


def test_job_and_battery_validation():
    with pytest.raises(ValueError):
        Job(job_id="p", name="pump", kw=5, duration_h=4, window_start=10, window_end=12, usual_start=10)
    with pytest.raises(ValueError):
        Battery(usable_kwh=10, max_power_kw=5, soc_min_kwh=2, soc_max_kwh=9, eta_charge=0.96,
                eta_discharge=0.96, pack_cost_inr=1, cycle_life=1, initial_soc_kwh=1)
    b = Battery(usable_kwh=10, max_power_kw=5, soc_min_kwh=1, soc_max_kwh=10, eta_charge=0.96,
                eta_discharge=0.96, pack_cost_inr=220000, cycle_life=6000, initial_soc_kwh=5)
    assert b.wear_cost_inr_per_kwh == pytest.approx(220000 / 60000)


def test_assumptions_endpoint_lists_every_register_key():
    raw = yaml.safe_load((get_settings().data_dir / "assumptions.yaml").read_text())
    body = TestClient(create_app()).get("/assumptions").json()
    keys = {a["key"] for a in body["assumptions"]}
    assert keys == {r["key"] for r in raw}
    assert all(a["verified"] is False for a in body["assumptions"])
    assert all(a["check_source"] for a in body["assumptions"])
