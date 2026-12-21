import pytest

from app.agents import model as model_mod
from app.core.guard.numbers import allowed_numbers, check, extract_numbers

TOOL = {"plan_cost_inr": 845.37, "baseline_cost_inr": 976.2, "saving_inr": 130.83, "share": 0.27,
        "job_starts": {"borewell_pump": 9}, "peak_kva": 25.04, "note": "Peak 18:00-22:00 at ₹10.74/kWh"}


def test_extract_handles_rupees_grouping_percent_and_ranges():
    text = "Save ₹1,30,456.5 (27%) by running 09:00–12:00 at 25.0 kVA; PM2.5 and CO2 are skipped."
    assert extract_numbers(text) == [130456.5, 27.0, 9.0, 0.0, 12.0, 0.0, 25.0]


def test_reply_from_tool_numbers_passes():
    allowed = allowed_numbers([TOOL], "pump at 13:00 or 19:00?")
    reply = "Run the pump at 09:00. It costs ₹845 instead of ₹976, saving ₹131 (27%). Peak is 25 kVA, rate ₹10.74."
    assert check(reply, allowed).ok


def test_invented_number_fails_and_is_reported():
    result = check("This saves ₹2,400 a month.", allowed_numbers([TOOL]))
    assert not result.ok and result.offending == [2400.0]


def test_numbers_in_json_strings_are_allowed():
    allowed = allowed_numbers(['{"recovered_kwh": 76.8, "cost": 450}'])
    assert check("Cleaning recovers 76.8 kWh for ₹450.", allowed).ok


def test_status_reports_model_unavailable_when_disabled(monkeypatch, client):
    monkeypatch.setenv("LLM_DISABLED", "true")
    from app.config import get_settings

    get_settings.cache_clear()
    model_mod.reset_probe()
    assert client.get("/status").json()["llm_available"] is False
    get_settings.cache_clear()


@pytest.mark.parametrize("creds", [True, False])
def test_probe_follows_credentials(monkeypatch, creds):
    monkeypatch.setattr(model_mod, "_credentials_available", lambda: creds)
    model_mod.reset_probe()
    assert model_mod.llm_available() is creds
    model_mod.reset_probe()
