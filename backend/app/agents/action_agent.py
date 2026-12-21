"""Action agent tools: propose plans (never approve) and list alerts (Requirements 10.4, 11.10)."""

from __future__ import annotations

from dataclasses import replace

from strands import Agent, tool
from strands.models.model import Model

from app.agents.context import AgentContext
from app.agents.prompts import ACTION_AGENT_PROMPT
from app.agents.summaries import plan_summary
from app.core.optimizer.milp import Infeasible, plan_day
from app.core.plans.store import PlanDraft


def propose(ctx: AgentContext, job_starts: dict[str, int] | None, reason: str) -> dict:
    """Create a Proposed plan; given starts are fixed, the battery is optimised around them."""
    inp = ctx.services.plan_input(ctx.site_id)
    jobs = {j.job_id: j for j in inp.jobs}
    fixed = {}
    for jid, start in (job_starts or {}).items():
        job = jobs.get(jid)
        if job is None:
            return {"created": False, "error": f"Unknown job {jid}. Known jobs: {', '.join(jobs)}."}
        if not (job.window_start <= start and start + job.duration_h <= job.window_end):
            return {"created": False, "error": f"{job.name} must run between {job.window_start}:00 and "
                                               f"{job.window_end}:00."}
        fixed[jid] = int(start)
    result = plan_day(replace(inp, fixed_starts=fixed) if fixed else inp)
    if isinstance(result, Infeasible):
        return {"created": False, **result.to_json()}
    plan = ctx.store.create_proposed(PlanDraft(
        site_id=ctx.site_id, day=result.day, origin="advisor", reason=reason or "Proposed by the Solar Advisor",
        job_starts=result.job_starts, hourly=result.hourly, plan_cost_inr=result.plan_cost_inr,
        baseline_cost_inr=result.baseline_cost_inr), ctx.now)
    return {"created": True, "plan_id": plan.plan_id, "state": plan.state, **plan_summary(result),
            "note": "The user must approve this plan in the app before it takes effect."}


def action_tools(ctx: AgentContext) -> list:
    @tool
    def propose_plan(job_starts: dict[str, int] | None = None, reason: str = "") -> dict:
        """Submit a Proposed plan for tomorrow. job_starts maps job ids to start hours (0-23); omitted jobs are
        optimised. The plan only takes effect after the user approves it."""
        return propose(ctx, job_starts, reason)

    @tool
    def list_alerts() -> list[dict]:
        """Recent replan proposals, penalty warnings and approvals for the current site."""
        return [a.model_dump(mode="json") for a in ctx.store.list_alerts(ctx.site_id)[:10]]

    return [propose_plan, list_alerts]


def build_action_agent(model: Model, ctx: AgentContext) -> Agent:
    return Agent(model=model, tools=action_tools(ctx), system_prompt=ACTION_AGENT_PROMPT, callback_handler=None,
                 name="action_agent",
                 description="Proposes schedule changes as plans for the user to approve, and reports alerts.")
