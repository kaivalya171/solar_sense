"""ScriptedModel: a deterministic Strands model for tests and LLM-free demos.

Each script step is either {"tool": name, "input": {...}} (the model calls a tool) or
{"text": "..."} (the model replies). A callable step receives the conversation messages and
returns a step, so tests can build replies from earlier tool results.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterable, Callable
from typing import Any

from strands.models.model import Model

Step = dict | Callable[[list], dict]


class ScriptedModel(Model):
    def __init__(self, steps: list[Step], structured: list[Any] | None = None):
        self.steps = list(steps)
        self.structured = list(structured or [])
        self.calls: list[dict] = []
        self.config: dict = {"model_id": "scripted"}

    def update_config(self, **model_config: Any) -> None:
        self.config.update(model_config)

    def get_config(self) -> Any:
        return self.config

    async def stream(self, messages, tool_specs=None, system_prompt=None, **kwargs) -> AsyncIterable[dict]:
        self.calls.append({"messages": messages, "system_prompt": system_prompt,
                           "tools": [t["name"] for t in (tool_specs or [])]})
        step = self.steps.pop(0) if self.steps else {"text": ""}
        if callable(step):
            step = step(messages)
        yield {"messageStart": {"role": "assistant"}}
        if "tool" in step:
            yield {"contentBlockStart": {"start": {"toolUse": {"toolUseId": f"t{uuid.uuid4().hex[:8]}",
                                                                "name": step["tool"]}}}}
            yield {"contentBlockDelta": {"delta": {"toolUse": {"input": json.dumps(step.get("input", {}))}}}}
            yield {"contentBlockStop": {}}
            yield {"messageStop": {"stopReason": "tool_use"}}
        else:
            yield {"contentBlockStart": {"start": {}}}
            yield {"contentBlockDelta": {"delta": {"text": step.get("text", "")}}}
            yield {"contentBlockStop": {}}
            yield {"messageStop": {"stopReason": "end_turn"}}
        yield {"metadata": {"usage": {"inputTokens": 1, "outputTokens": 1, "totalTokens": 2},
                            "metrics": {"latencyMs": 1}}}

    async def structured_output(self, output_model, prompt, system_prompt=None, **kwargs):
        value = self.structured.pop(0)
        yield {"output": output_model.model_validate(value) if isinstance(value, dict) else value}
