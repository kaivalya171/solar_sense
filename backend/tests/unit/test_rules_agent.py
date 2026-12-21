import pytest

from app.agents.rules_agent import explain_rules
from app.agents.scripted import ScriptedModel
from app.core.billing.rules import select_rules
from app.core.data.tariff_book import get_tariff_book


@pytest.fixture
def rules_json(app):
    profile = app.state.registry.get_profile("ajmer_school")
    return select_rules(profile, get_tariff_book()).to_json()


def test_explanation_using_tool_values_passes(rules_json):
    model = ScriptedModel([{"tool": "get_selected_rules"},
                           {"text": "Units above 500 cost ₹8.95. Solar hours 9:00-17:00 get 20% off."}])
    out = explain_rules(model, rules_json)
    assert out.status == "ok" and "8.95" in out.text
    assert out.trace.names() == ["get_selected_rules"]


def test_invented_rate_is_rewritten_then_templated(rules_json):
    model = ScriptedModel([{"tool": "get_selected_rules"}, {"text": "Peak units cost ₹14.20."},
                           {"text": "Still ₹14.20."}])
    out = explain_rules(model, rules_json)
    assert out.status == "templated" and 14.2 in out.offending
    assert "14.20" not in out.text and "Non-Domestic" in out.text


def test_rewrite_accepted(rules_json):
    model = ScriptedModel([{"tool": "get_selected_rules"}, {"text": "Peak units cost ₹14.20."},
                           {"text": "Peak units cost 20% more than normal."}])
    out = explain_rules(model, rules_json)
    assert out.status == "rewritten" and out.text == "Peak units cost 20% more than normal."


def test_endpoint(app, client):
    app.state.llm_available = lambda: True
    app.state.model_factory = lambda purpose: ScriptedModel(
        [{"tool": "get_selected_rules"}, {"text": "Your bill uses telescopic slabs."}])
    body = client.post("/tariff/explain", json={"site_id": "ajmer_school"}).json()
    assert body == {"text": "Your bill uses telescopic slabs.", "status": "ok"}
    app.state.llm_available = lambda: False
    assert client.post("/tariff/explain", json={"site_id": "ajmer_school"}).status_code == 503


@pytest.mark.integration
def test_bedrock_explanation_passes_guard(rules_json):
    from app.agents.model import bedrock_model

    out = explain_rules(bedrock_model("rules"), rules_json)
    assert out.status in ("ok", "rewritten") and out.text
