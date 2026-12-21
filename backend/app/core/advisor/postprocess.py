"""Deterministic notes added to Advisor replies (Requirements 11.8, 11.9)."""

from __future__ import annotations

import re

SAFETY_NOTE = ("Safety: rooftop, electrical, inverter and cleaning work can be dangerous. Consult a qualified "
               "installer or your DISCOM before doing it.")
ESTIMATE_NOTE = "Savings figures are estimates, not financial advice."

_SAFETY_TERMS = re.compile(r"\b(roof|rooftop|ladder|wiring|wire|cable|electrical|electrician|inverter|earthing|"
                           r"clean|cleaning|wash|washing the panels|brush|install|installation)\b", re.I)
_MONEY = re.compile(r"(₹|\bRs\.?\s?|\bINR\b|\brupees?\b)", re.I)
SAFETY_TOOLS = {"search_guides", "cleaning_advice", "forecast_agent"}


def needs_safety_note(reply: str, tool_names: list[str]) -> bool:
    return bool(_SAFETY_TERMS.search(reply)) or any(n in SAFETY_TOOLS and "clean" in reply.lower()
                                                    for n in tool_names)


def has_savings_figure(reply: str) -> bool:
    return bool(_MONEY.search(reply))


def add_required_notes(reply: str, tool_names: list[str]) -> tuple[str, list[str]]:
    notes = []
    if needs_safety_note(reply, tool_names) and SAFETY_NOTE not in reply:
        notes.append(SAFETY_NOTE)
    if has_savings_figure(reply) and ESTIMATE_NOTE not in reply:
        notes.append(ESTIMATE_NOTE)
    text = reply if not notes else reply.rstrip() + "\n\n" + "\n".join(f"_{n}_" for n in notes)
    return text, notes
