"""Solar Advisor coordinator (Requirements 11.1–11.10, 11.14, 12.2–12.4).

The coordinator routes each question to specialist agents (as tools) and to the What_If,
Usage_Insights and guide-search tools. All agents share one ToolTrace, so every number any of them
saw can be quoted. After the reply streams, the Number_Guard runs (one rewrite, then a templated
summary) and the required safety and estimate notes are added.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import timedelta

from strands import Agent, tool
from strands.models.model import Model

from app.agents.action_agent import build_action_agent
from app.agents.context import AgentContext
from app.agents.forecast_agent import build_forecast_agent
from app.agents.guarded import REWRITE_PROMPT, ToolTrace
from app.agents.planner_agent import build_planner_agent
from app.agents.prompts import COORDINATOR_PROMPT
from app.agents.rules_agent import build_rules_agent
from app.agents.summaries import fmt_hour
from app.core.advisor.guides import search_guides as guide_search
from app.core.advisor.postprocess import add_required_notes
from app.core.advisor.usage_insights import usage_insights as compute_usage
from app.core.advisor.what_if import WhatIfChanges
from app.core.advisor.what_if import what_if as run_what_if
from app.core.billing.rules import select_rules
from app.core.data.tariff_book import get_tariff_book
from app.core.guard.numbers import allowed_numbers, check

MAX_HISTORY_MESSAGES = 40


@dataclass
class SessionMemory:
    """Conversation history per session (in-process). Deployed runs use the Strands S3 session manager."""

    histories: dict[str, list] = field(default_factory=dict)

    def get(self, session_id: str) -> list:
        return json.loads(json.dumps(self.histories.get(session_id, []), default=str))

    def put(self, session_id: str, messages: list) -> None:
        self.histories[session_id] = json.loads(json.dumps(messages[-MAX_HISTORY_MESSAGES:], default=str))


def site_context(ctx: AgentContext, page: str) -> dict:
    p = ctx.services.registry.confirmed_profile(ctx.site_id)
    return {"site": p.name or ctx.site_id, "discom": p.discom, "category": p.category,
            "sanctioned_load_kw": p.sanctioned_kw, "contract_demand_kva": p.contract_demand_kva,
            "metering_type": p.metering_type, "pv_kwp": p.pv.kwp,
            "battery_kwh": p.battery.usable_kwh if p.battery else None,
            "deferrable_jobs": [{"job_id": j.job_id, "name": j.name, "kw": j.kw, "hours": j.duration_h,
                                 "window": f"{fmt_hour(j.window_start)}-{fmt_hour(j.window_end)}"} for j in p.jobs],
            "plan_day": (ctx.services.today + timedelta(days=1)).isoformat(),
            "current_page": page}


def advisor_tools(ctx: AgentContext) -> list:
    @tool
    def what_if(pv_kwp: float | None = None, battery_kwh: float | None = None,
                shift_jobs: dict[str, int] | None = None, metering_type: str | None = None,
                cleaning_every_days: int | None = None) -> dict:
        """Simulate a change for the current site and report the change in annual cost, annual grid import,
        peak apparent power and CO2. pv_kwp: new solar size; battery_kwh: battery size (0 = none);
        shift_jobs: job id -> new usual start hour; metering_type: net, gross or net_billing;
        cleaning_every_days: panel cleaning interval. Nothing is saved."""
        try:
            changes = WhatIfChanges(pv_kwp=pv_kwp, battery_kwh=battery_kwh, shift_jobs=shift_jobs,
                                    metering_type=metering_type, cleaning_every_days=cleaning_every_days)
            return run_what_if(ctx.services, ctx.site_id, changes).model_dump()
        except ValueError as exc:
            return {"error": str(exc)}

    @tool
    def usage_insights() -> dict:
        """Monthly units and bills, share of use in the peak window, slab reached each month, and loads that
        could move into solar hours with their annual saving."""
        return compute_usage(ctx.services, ctx.site_id)

    @tool
    def search_guides(query: str) -> list[dict]:
        """Search the SolarSense guide library on solar practice (cleaning, metering, batteries, inverters,
        appliance timing, contract demand, dust season, safety). Returns excerpts with source links."""
        return [h.to_json() for h in guide_search(query)]

    return [what_if, usage_insights, search_guides]


def build_coordinator(model_for, ctx: AgentContext, page: str, history: list,
                      session_manager=None) -> tuple[Agent, ToolTrace, dict]:
    trace = ToolTrace()
    rules_json = select_rules(ctx.services.registry.confirmed_profile(ctx.site_id), get_tariff_book()).to_json()
    rules_agent, _ = build_rules_agent(model_for("rules"), rules_json)
    rules_agent.name, rules_agent.description = "rules_agent", "Explains which tariff rules apply and their sources."
    specialists = [rules_agent, build_forecast_agent(model_for("forecast"), ctx),
                   build_planner_agent(model_for("planner"), ctx), build_action_agent(model_for("action"), ctx)]
    for a in specialists:
        trace.attach(a)
    context = site_context(ctx, page)
    system = COORDINATOR_PROMPT + "\n\nCurrent site and page (JSON):\n" + json.dumps(context)
    kwargs = {"session_manager": session_manager} if session_manager else {"messages": history}
    agent = Agent(model=model_for("coordinator"), tools=[*specialists, *advisor_tools(ctx)], system_prompt=system,
                  callback_handler=None, name="solar_advisor", **kwargs)
    trace.attach(agent)
    return agent, trace, context


def cards_from(trace: ToolTrace, site_id: str) -> list[dict]:
    cards, seen_guides = [], set()
    for name, result in trace.calls:
        if name == "propose_plan" and isinstance(result, dict) and result.get("created"):
            cards.append({"kind": "plan", "plan_id": result["plan_id"], "site_id": site_id,
                          "job_starts": {j["job_id"]: int(j["start"][:2]) for j in result.get("jobs", [])},
                          "plan_cost_inr": result["plan_cost_inr"],
                          "baseline_cost_inr": result["usual_schedule_cost_inr"]})
        elif name == "what_if" and isinstance(result, dict) and "delta_annual_cost_inr" in result:
            cards.append({"kind": "what_if", "description": result["description"],
                          "delta_annual_cost_inr": result["delta_annual_cost_inr"],
                          "delta_annual_import_kwh": result["delta_annual_import_kwh"],
                          "delta_peak_kva": result["delta_peak_kva"]})
        elif name == "search_guides" and isinstance(result, list):
            for hit in result[:2]:
                if hit["slug"] not in seen_guides:
                    seen_guides.add(hit["slug"])
                    cards.append({"kind": "guide", "title": hit["title"], "source_url": hit["source_url"]})
        elif name == "get_selected_rules" and isinstance(result, dict) and result.get("matched"):
            for r in result["rules"][:3]:
                cards.append({"kind": "citation", "rule_id": r["rule_id"], "citation": r["citation"]})
    return cards


def templated_summary(trace: ToolTrace) -> str:
    lines = []
    for name, r in trace.calls:
        if not isinstance(r, dict | list):
            continue
        if name in ("plan_preview", "propose_plan") and isinstance(r, dict) and r.get("feasible"):
            jobs = ", ".join(f"{j['name']} {j['start']}-{j['end']}" for j in r["jobs"])
            lines.append(f"Tomorrow's plan: {jobs}. Cost ₹{r['plan_cost_inr']:,.2f} against "
                         f"₹{r['usual_schedule_cost_inr']:,.2f} on the usual schedule.")
        elif name == "what_if" and isinstance(r, dict) and "description" in r:
            lines.append(f"With {r['description']}: annual cost changes by ₹{r['delta_annual_cost_inr']:,.2f}, "
                         f"grid import by {r['delta_annual_import_kwh']:,.1f} kWh and peak demand by "
                         f"{r['delta_peak_kva']:,.2f} kVA.")
        elif name == "usage_insights" and isinstance(r, dict):
            lines.append(f"Your highest bill is in {r['highest_bill_month']} (₹{r['highest_bill_inr']:,.2f}).")
        elif name == "cleaning_advice" and isinstance(r, dict):
            lines.append("Cleaning does not pay this week." if r["no_cleaning"]
                         else f"Clean on {r['recommended_day']}: it recovers {r['recovered_kwh']:.1f} kWh worth "
                              f"₹{r['recovered_value_inr']:,.2f}.")
        elif name == "search_guides" and isinstance(r, list) and r:
            lines.append(f"See the guide \"{r[0]['title']}\".")
    return " ".join(lines) or ("I could not give a verified answer to that. The Plan, Reality and Tomorrow pages "
                               "show the computed figures for this site.")


def _sse(event: dict) -> str:
    return f"data: {json.dumps(event, default=str)}\n\n"


async def chat_events(agent: Agent, trace: ToolTrace, context: dict, message: str, site_id: str,
                      on_done) -> AsyncIterator[str]:
    message_id = uuid.uuid4().hex[:12]
    text = ""
    result_text = ""
    try:
        async for event in agent.stream_async(message):
            if isinstance(event, dict):
                delta = event.get("data")
                if delta:
                    text += delta
                    yield _sse({"type": "delta", "text": delta})
                if "result" in event and event["result"] is not None:
                    result_text = str(event["result"]).strip()
        # Use the final completed AgentResult when available so aborted fallback/retry fragments are replaced.
        final = result_text or text.strip()
        allowed = allowed_numbers([*trace.results, context], message)
        verdict = check(final, allowed)
        if not verdict.ok:
            bad = ", ".join(f"{n:g}" for n in verdict.offending)
            rewritten = str(await agent.invoke_async(REWRITE_PROMPT.format(bad=bad))).strip()
            allowed = allowed_numbers([*trace.results, context], message)
            final = rewritten if check(rewritten, allowed).ok else templated_summary(trace)
        noted, _ = add_required_notes(final, trace.names())
        if noted != text:
            yield _sse({"type": "replace", "text": noted})
        for card in cards_from(trace, site_id):
            yield _sse({"type": "card", "card": card})
        on_done(agent)
        yield _sse({"type": "done", "messageId": message_id})
    except Exception as exc:  # surface model or tool failures to the UI instead of a broken stream
        yield _sse({"type": "error", "message": f"The advisor could not answer: {type(exc).__name__}."})


__all__ = ["SessionMemory", "build_coordinator", "chat_events", "cards_from", "templated_summary", "Model"]
