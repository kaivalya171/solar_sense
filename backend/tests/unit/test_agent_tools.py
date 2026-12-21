from datetime import UTC, datetime

import pytest

from app.agents.action_agent import action_tools, build_action_agent
from app.agents.context import AgentContext
from app.agents.forecast_agent import forecast_tools
from app.agents.planner_agent import planner_tools
from app.agents.scripted import ScriptedModel
from app.agents.summaries import cleaning_summary, forecast_summary, plan_summary

NOW = datetime(2024, 5, 20, 18, tzinfo=UTC)


@pytest.fixture
def ctx(app):
    return AgentContext(app.state.services, app.state.plan_store, app.state.notifier, "ajmer_school", NOW)


def _call(tools, name, **kw):
    t = next(t for t in tools if t.tool_name == name)
    return t(**kw)


def test_forecast_tools_return_engine_results(ctx):
    f = ctx.services.forecast("ajmer_school")
    tools = forecast_tools(ctx)
    assert _call(tools, "forecast_tomorrow") == forecast_summary(f)
    assert _call(tools, "cleaning_advice") == cleaning_summary(f)


def test_planner_tools_return_engine_results(ctx):
    tools = planner_tools(ctx)
    assert _call(tools, "plan_preview") == plan_summary(ctx.services.preview("ajmer_school"))
    cheap = _call(tools, "plan_preview", battery_pack_cost_inr=100000)
    assert cheap == plan_summary(ctx.services.preview("ajmer_school", 100000))
    base = _call(tools, "baseline")
    assert base["usual_schedule_cost_inr"] >= _call(tools, "plan_preview")["plan_cost_inr"]


def test_action_agent_proposes_without_touching_approved_plan(ctx, client):
    pid = client.post("/plans", json={"site_id": "ajmer_school"}).json()["plan_id"]
    client.post(f"/plans/{pid}/approve")
    agent = build_action_agent(ScriptedModel([{"tool": "propose_plan",
                                               "input": {"job_starts": {"borewell_pump": 10}, "reason": "user asked"}},
                                              {"text": "Proposed."}]), ctx)
    agent("Run the pump at 10:00")
    plans = ctx.store.list_for("ajmer_school", ctx.store.get(pid).day)
    advisor = [p for p in plans if p.origin == "advisor"]
    assert len(advisor) == 1 and advisor[0].state == "Proposed" and advisor[0].job_starts["borewell_pump"] == 10
    assert ctx.store.approved_for("ajmer_school", advisor[0].day).plan_id == pid
    assert "approve" not in " ".join(agent.tool_names)


def test_propose_rejects_out_of_window_and_unknown_jobs(ctx):
    tools = action_tools(ctx)
    assert _call(tools, "propose_plan", job_starts={"borewell_pump": 22})["created"] is False
    assert _call(tools, "propose_plan", job_starts={"nope": 9})["created"] is False
