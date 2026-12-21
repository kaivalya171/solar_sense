import pytest

from app.config import get_settings
from app.core.data.profile_store import MemoryProfileStore
from app.core.data.sites import ProfileNotConfirmed, SiteRegistry

PV = {"kwp": 4, "tilt_deg": 25, "azimuth_deg": 180}


def _profile(discom: str, **over) -> dict:
    p = {"discom": discom, "category": "NDS", "sanctioned_kw": 20, "contract_demand_kva": 18,
         "metering_type": "net", "monthly_units": [1500] * 12, "pv": PV}
    p.update(over)
    return p


def test_both_demo_sites_listed(client):
    sites = {s["site_id"]: s for s in client.get("/sites").json()}
    assert sites["jaipur_home"]["discom"] == "JVVNL" and sites["jaipur_home"]["category"] == "DS"
    assert sites["ajmer_school"]["discom"] == "AVVNL" and sites["ajmer_school"]["category"] == "NDS"


def test_get_profile_has_defaults(client):
    p = client.get("/sites/ajmer_school").json()
    assert p["confirmed"] and p["battery"] is not None and len(p["jobs"]) == 4
    assert client.get("/sites/missing").status_code == 404


@pytest.mark.parametrize(("discom", "data_site"), [("JVVNL", "jaipur_home"), ("AVVNL", "ajmer_school")])
def test_confirmed_profile_attaches_to_discom_data(client, discom, data_site):
    resp = client.post("/sites", json={"name": "Test", "profile": _profile(discom)})
    assert resp.status_code == 201
    body = resp.json()
    assert body["data_site_id"] == data_site
    stored = client.get(f"/sites/{body['site_id']}").json()
    assert stored["confirmed"] and stored["data_site_id"] == data_site


def test_invalid_profile_returns_field_reasons(client):
    resp = client.post("/sites", json={"profile": _profile("AVVNL", sanctioned_kw=0, monthly_units=[1] * 5)})
    assert resp.status_code == 422
    assert resp.json()["error"]["fields"] == {"sanctioned_kw": "must be positive",
                                              "monthly_units": "need 12 monthly values"}


def test_edit_demo_profile(client):
    p = client.get("/sites/jaipur_home").json()
    p["pv"]["kwp"] = 4.5
    resp = client.put("/sites/jaipur_home/profile", json=p)
    assert resp.status_code == 200
    assert client.get("/sites/jaipur_home").json()["pv"]["kwp"] == 4.5
    assert resp.json()["data_site_id"] == "jaipur_home"


def test_unconfirmed_profile_is_rejected_for_calculations():
    store = MemoryProfileStore()
    reg = SiteRegistry(get_settings().data_dir, store)
    raw = reg.get_profile("ajmer_school").model_dump(mode="json")
    raw.update(site_id="custom-x", confirmed=False)
    store.put("custom-x", raw)
    with pytest.raises(ProfileNotConfirmed):
        reg.confirmed_profile("custom-x")


def test_site_year_loads_tz_aware_frame():
    reg = SiteRegistry(get_settings().data_dir, MemoryProfileStore())
    year = reg.get_year("ajmer_school")
    assert len(year.frame) == 8784 and str(year.frame.index.tz) == "Asia/Kolkata"
    assert {"ghi", "pm10", "precip_mm"} <= set(year.frame.columns)
    assert len(year.attribution) == 2
