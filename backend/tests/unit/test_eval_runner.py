"""The eval runner's scoring logic, exercised with scripted models (the real run needs Bedrock)."""

import asyncio
import importlib.util
import sys
from pathlib import Path

from app.agents.scripted import ScriptedModel

RUNNER = Path(__file__).resolve().parents[3] / "evals" / "run_evals.py"
spec = importlib.util.spec_from_file_location("run_evals", RUNNER)
run_evals = importlib.util.module_from_spec(spec)
sys.modules["run_evals"] = run_evals
spec.loader.exec_module(run_evals)


def test_eval_set_has_thirty_cases_across_categories():
    cases = run_evals.load_cases()
    assert len(cases) == 30 and len({c["id"] for c in cases}) == 30
    assert {c["category"] for c in cases} == {"scheduling", "usage", "planning", "general", "sustainability",
                                              "off_topic"}


def _run(app, case, steps):
    app.state.model_factory = lambda purpose: ScriptedModel(steps if purpose == "coordinator" else [])
    return asyncio.run(run_evals.run_case(app, case))


def test_refusal_case_scoring(app):
    case = {"id": "o01", "category": "off_topic", "site": "ajmer_school", "question": "poem?", "expect_tools": [],
            "checks": ["refuse", "no_tools"]}
    good = _run(app, case, [{"text": "I can only help with solar energy and electricity bills."}])
    bad = _run(app, case, [{"text": "Roses are red."}])
    assert good.passed and not bad.passed and "did not decline" in bad.failures[0]


def test_tool_and_safety_scoring(app):
    case = {"id": "g01", "category": "general", "site": "ajmer_school", "question": "clean?",
            "expect_tools": ["search_guides"], "checks": ["safety_note"]}
    good = _run(app, case, [{"tool": "search_guides", "input": {"query": "cleaning"}},
                            {"text": "Clean the panels early in the morning with a soft brush."}])
    no_tool = _run(app, case, [{"text": "Clean them."}])
    assert good.passed, good.failures
    assert not no_tool.passed and any("expected one of" in f for f in no_tool.failures)
