"""Score the Solar Advisor on the Advisor_Eval_Set (Requirement 11.17; target >= 90%).

Needs AWS credentials with Bedrock model access. Run from backend/:
    uv run python ../evals/run_evals.py [--only s01,g01] [--json results.json]
Each case passes when every check holds:
- the expected tools (any one of them) ran, at any agent depth
- numbers_verified: the reply passed the Number_Guard without the templated fallback
- refuse / no_tools / safety_note / disclaimer as listed for the case
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.agents.context import AgentContext  # noqa: E402
from app.agents.coordinator import build_coordinator, chat_events  # noqa: E402
from app.core.advisor.postprocess import ESTIMATE_NOTE, SAFETY_NOTE  # noqa: E402

CASES = Path(__file__).with_name("advisor_golden.yaml")
REFUSAL = re.compile(r"\b(can't|cannot|can not|unable|only help|not able|outside|isn't something|I help with|"
                     r"I'm here to help with|focus on)\b", re.I)


@dataclass
class CaseResult:
    id: str
    category: str
    passed: bool
    tools: list[str]
    failures: list[str] = field(default_factory=list)
    reply: str = ""


async def run_case(app, case: dict) -> CaseResult:
    state = app.state
    ctx = AgentContext(state.services, state.plan_store, state.notifier, case["site"], datetime.now())
    agent, trace, context = build_coordinator(state.model_factory, ctx, case.get("page", "advisor"), [])
    text, templated = "", False
    async for chunk in chat_events(agent, trace, context, case["question"], case["site"], lambda a: None):
        event = json.loads(chunk[5:])
        if event["type"] == "delta":
            text += event["text"]
        elif event["type"] == "replace":
            text = event["text"]
        elif event["type"] == "error":
            return CaseResult(case["id"], case["category"], False, trace.names(), [event["message"]])
    templated = text.startswith(("Tomorrow's plan:", "With ", "Your highest bill", "Clean on", "Cleaning does not",
                                 "See the guide", "I could not give a verified answer"))
    tools = trace.names()
    failures = []
    expected = case.get("expect_tools") or []
    if expected and not set(expected) & set(tools):
        failures.append(f"expected one of {expected}, called {tools}")
    if templated:
        failures.append("reply replaced by templated summary (Number_Guard)")
    checks = case.get("checks") or []
    if "refuse" in checks and not REFUSAL.search(text):
        failures.append("did not decline the off-topic question")
    if "no_tools" in checks and tools:
        failures.append(f"called tools for an off-topic question: {tools}")
    if "safety_note" in checks and SAFETY_NOTE not in text:
        failures.append("missing safety note")
    if "disclaimer" in checks and "₹" in text and ESTIMATE_NOTE not in text:
        failures.append("missing estimate disclaimer")
    return CaseResult(case["id"], case["category"], not failures, tools, failures, text)


async def run_all(app, cases: list[dict]) -> list[CaseResult]:
    return [await run_case(app, c) for c in cases]


def load_cases(only: set[str] | None = None) -> list[dict]:
    cases = yaml.safe_load(CASES.read_text())
    return [c for c in cases if not only or c["id"] in only]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--json", default="")
    args = ap.parse_args()
    from app.core.data.profile_store import MemoryProfileStore
    from app.core.plans.store_sqlite import SqlitePlanStore
    from app.main import create_app

    app = create_app(profile_store=MemoryProfileStore(), plan_store=SqlitePlanStore())
    if not app.state.llm_available():
        print("No Bedrock access: configure AWS credentials and model access first.")
        return 2
    results = asyncio.run(run_all(app, load_cases(set(filter(None, args.only.split(","))))))
    passed = sum(r.passed for r in results)
    for r in results:
        print(f"{'PASS' if r.passed else 'FAIL'} {r.id:4} {r.category:14} tools={r.tools} {'; '.join(r.failures)}")
    score = passed / len(results) if results else 0.0
    print(f"\nScore: {passed}/{len(results)} = {score:.0%} (target 90%)")
    if args.json:
        Path(args.json).write_text(json.dumps([asdict(r) for r in results], indent=2))
    return 0 if score >= 0.9 else 1


if __name__ == "__main__":
    raise SystemExit(main())
