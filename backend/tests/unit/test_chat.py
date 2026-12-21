import json

import pytest

from app.agents.scripted import ScriptedModel


def events(resp) -> list[dict]:
    return [json.loads(line[5:]) for line in resp.text.splitlines() if line.startswith("data:")]


def final_text(evts) -> str:
    text = "".join(e["text"] for e in evts if e["type"] == "delta")
    for e in evts:
        if e["type"] == "replace":
            text = e["text"]
    return text


@pytest.fixture
def scripted(app):
    """Install scripted models per purpose; returns a setter taking {purpose: [steps]}."""
    app.state.llm_available = lambda: True
    models: dict[str, ScriptedModel] = {}

    def install(scripts: dict[str, list]):
        models.clear()
        for purpose, steps in scripts.items():
            models[purpose] = ScriptedModel(steps)
        app.state.model_factory = lambda purpose: models.get(purpose) or ScriptedModel([])
        return models

    return install


def ask(client, message, session="s1", page="plan"):
    return client.post("/chat", json={"session_id": session, "site_id": "ajmer_school", "page": page,
                                      "message": message})


def test_scheduling_question_routes_to_planner_and_streams(client, scripted):
    def reply(messages):
        result = json.loads(messages[-1]["content"][0]["toolResult"]["content"][0]["text"])
        return {"text": f"Run the borewell pump from {result['jobs'][0]['start']}. "
                        f"The plan costs ₹{result['plan_cost_inr']:.0f}."}

    models = scripted({
        "coordinator": [{"tool": "planner_agent", "input": {"input": "pump timing"}}, {"text": "See planner."}],
        "planner": [{"tool": "plan_preview", "input": {}}, reply],
    })
    resp = ask(client, "Should I run the borewell pump at 1 pm or 7 pm?")
    evts = events(resp)
    assert resp.headers["content-type"].startswith("text/event-stream")
    assert [e["type"] for e in evts][-1] == "done"
    assert any(e["type"] == "delta" for e in evts)
    assert "planner_agent" in models["coordinator"].calls[0]["tools"]


def test_usage_and_what_if_and_guides(client, scripted):
    scripted({"coordinator": [{"tool": "usage_insights"}, {"text": "Your highest bill month is shown above."}]})
    evts = events(ask(client, "Why is my bill high in May?"))
    assert evts[-1]["type"] == "done"

    scripted({"coordinator": [{"tool": "what_if", "input": {"battery_kwh": 5}},
                              {"text": "A 5 kWh battery changes your annual cost as shown."}]})
    evts = events(ask(client, "What if I add a 5 kWh battery?"))
    cards = [e["card"] for e in evts if e["type"] == "card"]
    assert cards and cards[0]["kind"] == "what_if" and "delta_peak_kva" in cards[0]

    scripted({"coordinator": [{"tool": "search_guides", "input": {"query": "clean panels"}},
                              {"text": "Clean the panels early in the morning with a soft brush."}]})
    evts = events(ask(client, "How should I clean my panels?"))
    assert any(e["type"] == "card" and e["card"]["kind"] == "guide" for e in evts)
    assert "qualified installer" in final_text(evts)


def test_invented_number_rewritten_once_then_templated(client, scripted):
    scripted({"coordinator": [{"tool": "usage_insights"}, {"text": "You will save ₹98,765 a year."},
                              {"text": "Still ₹98,765."}]})
    text = final_text(events(ask(client, "How much will I save?")))
    assert "98,765" not in text and "highest bill" in text

    scripted({"coordinator": [{"tool": "usage_insights"}, {"text": "You will save ₹98,765 a year."},
                              {"text": "Check the Reality page for your yearly savings."}]})
    assert final_text(events(ask(client, "How much will I save?", session="s2"))) == \
        "Check the Reality page for your yearly savings."


def test_advisor_proposal_creates_plan_card(client, scripted):
    scripted({"coordinator": [{"tool": "action_agent", "input": {"input": "pump at 11"}}, {"text": "Proposed."}],
              "action": [{"tool": "propose_plan", "input": {"job_starts": {"borewell_pump": 11}}},
                         {"text": "Proposed a plan."}]})
    evts = events(ask(client, "Please move the pump to 11:00"))
    card = next(e["card"] for e in evts if e["type"] == "card" and e["card"]["kind"] == "plan")
    plans = client.get("/plans", params={"site_id": "ajmer_school"}).json()
    assert any(p["plan_id"] == card["plan_id"] and p["state"] == "Proposed" and p["origin"] == "advisor"
               for p in plans)
    assert card["job_starts"]["borewell_pump"] == 11


def test_session_history_is_used(client, scripted):
    models = scripted({"coordinator": [{"text": "First answer."}]})
    ask(client, "first question", session="mem")
    models = scripted({"coordinator": [{"text": "Second answer."}]})
    ask(client, "second question", session="mem")
    texts = [b.get("text", "") for m in models["coordinator"].calls[0]["messages"] for b in m["content"]]
    assert "first question" in texts and "First answer." in texts


def test_feedback_and_unavailable(app, client, scripted):
    scripted({"coordinator": [{"text": "ok"}]})
    resp = client.post("/chat/feedback", json={"session_id": "s1", "message_id": "m1", "rating": "up"})
    assert resp.status_code == 204
    assert app.state.plan_store.list_feedback("s1")[0].rating == "up"
    app.state.llm_available = lambda: False
    assert ask(client, "hi").status_code == 503
