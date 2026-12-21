"""Rules_Agent: plain-language explanation of the selected tariff rules (Requirements 3.4, 3.5)."""

from __future__ import annotations

from strands import Agent, tool
from strands.models.model import Model

from app.agents.guarded import GuardedReply, ToolTrace, run_guarded
from app.agents.prompts import RULES_AGENT_PROMPT


def rules_template(trace: ToolTrace) -> str:
    for name, result in trace.calls:
        if name == "get_selected_rules" and isinstance(result, dict) and result.get("matched"):
            parts = [r["description"] for r in result["rules"]]
            return (f"Your tariff category is {result['category_name']}. The rules that apply are: "
                    + "; ".join(parts) + ". See the table below for each value and its source.")
    return "See the table below for the tariff rules that apply to this site and their sources."


def build_rules_agent(model: Model, rules_json: dict) -> tuple[Agent, ToolTrace]:
    @tool
    def get_selected_rules() -> dict:
        """Return the tariff rules that apply to the current site, with values and citations."""
        return rules_json

    agent = Agent(model=model, tools=[get_selected_rules], system_prompt=RULES_AGENT_PROMPT, callback_handler=None,
                  name="rules_agent")
    trace = ToolTrace()
    trace.attach(agent)
    return agent, trace


def explain_rules(model: Model, rules_json: dict) -> GuardedReply:
    agent, trace = build_rules_agent(model, rules_json)
    return run_guarded(agent, trace, "Explain how these tariff rules affect my bill and my solar savings.", "",
                       rules_template, extra_allowed=[rules_json])
