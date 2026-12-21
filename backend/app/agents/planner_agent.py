"""Planner agent tools (Requirement 11.2)."""

from __future__ import annotations

from typing import Literal

from strands import Agent, tool
from strands.models.model import Model

from app.agents.context import AgentContext
from app.agents.prompts import PLANNER_AGENT_PROMPT
from app.agents.summaries import jobs_summary, plan_summary
from app.core.optimizer.milp import baseline as baseline_schedule


def planner_tools(ctx: AgentContext) -> list:
    @tool
    def plan_preview(battery_pack_cost_inr: float | None = None,
                     metering_type: Literal["net", "gross", "net_billing"] | None = None) -> dict:
        """Optimised day-ahead schedule for tomorrow (never above contract demand). Optional what-if overrides
        for the battery pack cost and metering type. Nothing is saved."""
        return plan_summary(ctx.services.preview(ctx.site_id, battery_pack_cost_inr, metering_type))

    @tool
    def baseline() -> dict:
        """Cost and timing of tomorrow if every job runs at its usual time and the battery is not used."""
        inp = ctx.services.plan_input(ctx.site_id)
        b = baseline_schedule(inp)
        return {"usual_schedule_cost_inr": round(b.cost_inr, 2),
                "jobs": jobs_summary(inp.jobs, {j.job_id: j.usual_start for j in inp.jobs}),
                "peak_apparent_power_kva": round(max(b.hourly.apparent_kva), 2),
                "contract_demand_kva": inp.contract_demand_kva,
                "respects_contract_demand": b.respects_contract_demand}

    return [plan_preview, baseline]


def build_planner_agent(model: Model, ctx: AgentContext) -> Agent:
    return Agent(model=model, tools=planner_tools(ctx), system_prompt=PLANNER_AGENT_PROMPT, callback_handler=None,
                 name="planner_agent",
                 description="Tomorrow's optimised schedule for pumps, heaters, laundry and battery vs the usual one.")
