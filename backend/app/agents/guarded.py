"""Run an agent turn, record tool results, and enforce the Number_Guard (Requirements 12.2–12.4).

On a failed check the agent is asked once to rewrite using only tool numbers; if the rewrite
also fails, the reply is replaced by a templated summary built from the tool results.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field

from strands import Agent
from strands.hooks import AfterToolCallEvent

from app.core.guard.numbers import allowed_numbers, check

REWRITE_PROMPT = ("Your last reply contained numbers that are not in the tool results: {bad}. Rewrite the reply "
                  "using only numbers that appear in the tool results or in my message. Do not call tools.")


@dataclass
class ToolTrace:
    """Tool name and parsed result of every tool call in the current turn."""

    calls: list[tuple[str, object]] = field(default_factory=list)

    def attach(self, agent: Agent) -> None:
        agent.add_hook(self._record, AfterToolCallEvent)

    def _record(self, event: AfterToolCallEvent) -> None:
        name = event.tool_use.get("name", "")
        for block in event.result.get("content", []):
            if "json" in block:
                self.calls.append((name, block["json"]))
            elif "text" in block:
                try:
                    self.calls.append((name, json.loads(block["text"])))
                except ValueError:
                    self.calls.append((name, block["text"]))

    @property
    def results(self) -> list[object]:
        return [r for _, r in self.calls]

    def names(self) -> list[str]:
        return [n for n, _ in self.calls]


@dataclass
class GuardedReply:
    text: str
    status: str  # "ok" | "rewritten" | "templated"
    offending: list[float]
    trace: ToolTrace


def run_guarded(agent: Agent, trace: ToolTrace, message: str | list, user_text: str,
                template: Callable[[ToolTrace], str], extra_allowed: list[object] | None = None) -> GuardedReply:
    first = str(agent(message)).strip()
    allowed = allowed_numbers([*trace.results, *(extra_allowed or [])], user_text)
    result = check(first, allowed)
    if result.ok:
        return GuardedReply(first, "ok", [], trace)
    bad = ", ".join(f"{n:g}" for n in result.offending)
    second = str(agent(REWRITE_PROMPT.format(bad=bad))).strip()
    allowed = allowed_numbers([*trace.results, *(extra_allowed or [])], user_text)
    if check(second, allowed).ok:
        return GuardedReply(second, "rewritten", result.offending, trace)
    return GuardedReply(template(trace), "templated", result.offending, trace)
