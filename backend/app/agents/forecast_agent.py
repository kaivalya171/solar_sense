"""Forecast_Agent tools (Requirements 7.1–7.4, 11.2)."""

from __future__ import annotations

from strands import Agent, tool
from strands.models.model import Model

from app.agents.context import AgentContext
from app.agents.prompts import FORECAST_AGENT_PROMPT
from app.agents.summaries import cleaning_summary, forecast_summary


def forecast_tools(ctx: AgentContext) -> list:
    cache: dict = {}

    def _forecast():
        if "f" not in cache:
            cache["f"] = ctx.services.forecast(ctx.site_id)
        return cache["f"]

    @tool
    def forecast_tomorrow() -> dict:
        """Tomorrow's hourly solar energy for the current site, with dust losses carried forward."""
        return forecast_summary(_forecast())

    @tool
    def cleaning_advice() -> dict:
        """Whether cleaning the panels in the next 7 days pays for itself, and on which day."""
        return cleaning_summary(_forecast())

    return [forecast_tomorrow, cleaning_advice]


def build_forecast_agent(model: Model, ctx: AgentContext) -> Agent:
    return Agent(model=model, tools=forecast_tools(ctx), system_prompt=FORECAST_AGENT_PROMPT, callback_handler=None,
                 name="forecast_agent", description="Tomorrow's solar forecast with dust, and panel cleaning advice.")
