"""Itemised monthly bill from hourly import and export (Requirements 4.1–4.9).

Hourly series start at 00:00 on the first day of the month, so element i is hour-of-day i % 24.
The function is pure: identical inputs give identical bills.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from app.core.billing.rules import RuleSelection
from app.core.models import Bill, BillLine, ExportRule, SiteProfile, Slab, YearMonth


@dataclass(frozen=True)
class TariffVariant:
    """Used by the Reality waterfall: switch ToD off, or settle exports as ideal net metering."""

    tod_enabled: bool = True
    export_mode: Literal["actual", "ideal_net"] = "actual"


# ------------------------------------------------------------------ slabs


def slab_charge(slabs: Sequence[Slab], units: float) -> float:
    """Telescopic charge: each unit pays the rate of the slab it falls in."""
    total = 0.0
    for s in slabs:
        upper = math.inf if s.to_units is None else s.to_units
        in_slab = min(max(units - s.from_units, 0.0), upper - s.from_units)
        total += s.rate_inr_per_kwh * in_slab
    return total


def slab_rate_at(slabs: Sequence[Slab], units: float) -> float:
    """Rate paid by the next unit after `units` have been billed."""
    for s in slabs:
        if s.to_units is None or units < s.to_units:
            return s.rate_inr_per_kwh
    return slabs[-1].rate_inr_per_kwh


def tod_factor(rules: RuleSelection, hour: int, base_rate: float) -> float:
    """INR/kWh added (or removed) by ToD windows at `hour` for a given base energy rate."""
    if rules.tod is None:
        return 0.0
    adj = 0.0
    for w in rules.tod.body:
        if w.contains(hour):
            adj += base_rate * w.adjustment / 100.0 if w.adjustment_kind == "percent" else w.adjustment
    return adj


def marginal_rate(rules: RuleSelection, month_to_date_units: float, hour: int, tod_enabled: bool = True) -> float:
    """Import cost of the next kWh at `hour` (slab rate plus ToD adjustment). Planner approximation."""
    base = slab_rate_at(rules.energy.body, month_to_date_units)
    return base + (tod_factor(rules, hour, base) if tod_enabled else 0.0)


def export_rate(rules: RuleSelection, month_to_date_units: float, hour: int) -> float:
    """Value of one exported kWh. Under net metering an export offsets an import unit of the same
    ToD slot, so it is worth that hour's import rate (Planner approximation)."""
    rule = rules.export
    if rule is None:
        return 0.0
    if rule.body.metering_type == "net":
        return marginal_rate(rules, month_to_date_units, hour)
    return rule.body.export_rate_inr_per_kwh


def hourly_export_cap_kwh(rule: ExportRule | None, profile: SiteProfile) -> float:
    """Per-hour export limit used by the Planner (monthly kWh caps are enforced only on the bill)."""
    if rule is None:
        return 0.0
    if rule.cap_kind == "pct_of_sanctioned":
        return profile.sanctioned_kw * rule.cap_value / 100.0
    return math.inf


def credited_export(rule: ExportRule, profile: SiteProfile, hourly_export: Sequence[float]) -> float:
    if rule.cap_kind == "pct_of_sanctioned":
        cap = profile.sanctioned_kw * rule.cap_value / 100.0
        return sum(min(e, cap) for e in hourly_export)
    total = sum(hourly_export)
    if rule.cap_kind == "kwh_per_month":
        return min(total, rule.cap_value)
    return total


# ------------------------------------------------------------------- bill


def compute_bill(
    rules: RuleSelection,
    profile: SiteProfile,
    month: YearMonth,
    hourly_import_kwh: Sequence[float],
    hourly_export_kwh: Sequence[float],
    variant: TariffVariant = TariffVariant(),
    max_demand_kva: float | None = None,
) -> Bill:
    if len(hourly_import_kwh) != len(hourly_export_kwh):
        raise ValueError("import and export series must have the same length")
    imp_total = float(sum(hourly_import_kwh))
    exp_total = float(sum(hourly_export_kwh))
    lines: list[BillLine] = []

    def add(kind, desc, qty, unit, amount, rule):
        lines.append(BillLine(kind=kind, description=desc, quantity=qty, unit=unit, amount_inr=amount,
                              rule_id=rule.rule_id, citation=rule.citation))

    # 1. fixed charges
    for r in rules.fixed:
        qty = {"per_kw": profile.sanctioned_kw, "per_kva": profile.contract_demand_kva, "per_connection": 1.0}[
            r.body.basis]
        add("fixed", r.description or "Fixed charge", qty, r.body.basis.removeprefix("per_"), qty * r.body.rate_inr, r)

    # 2. billed units and export settlement
    slabs = rules.energy.body
    export_rule = rules.export
    surplus_value = 0.0
    credited = 0.0
    ideal = variant.export_mode == "ideal_net"
    if export_rule is None:
        billed = imp_total
    elif ideal:
        credited = exp_total
        billed = max(imp_total - credited, 0.0)
        surplus_value = max(credited - imp_total, 0.0) * slabs[0].rate_inr_per_kwh
    elif export_rule.body.metering_type == "net":
        credited = credited_export(export_rule.body, profile, hourly_export_kwh)
        billed = max(imp_total - credited, 0.0)
        surplus_value = max(credited - imp_total, 0.0) * export_rule.body.export_rate_inr_per_kwh
    else:  # gross metering and net billing: all imports billed, exports paid at the export rate
        credited = credited_export(export_rule.body, profile, hourly_export_kwh)
        billed = imp_total
        surplus_value = credited * export_rule.body.export_rate_inr_per_kwh

    # 3. energy charge
    energy = slab_charge(slabs, billed)
    add("energy", "Energy charge (telescopic slabs)", billed, "kWh", energy, rules.energy)

    # 4. ToD adjustment on units imported inside each window (scaled when netting reduced billed units)
    if variant.tod_enabled and rules.tod is not None:
        netted = export_rule is not None and (ideal or export_rule.body.metering_type == "net")
        scale = (billed / imp_total if imp_total > 0 else 0.0) if netted else 1.0
        avg_rate = energy / billed if billed > 0 else 0.0
        tod_amount = 0.0
        in_window_units = 0.0
        for w in rules.tod.body:
            units = scale * sum(v for i, v in enumerate(hourly_import_kwh) if w.contains(i % 24))
            in_window_units += units
            rate = avg_rate * w.adjustment / 100.0 if w.adjustment_kind == "percent" else w.adjustment
            tod_amount += units * rate
        add("tod", "Time-of-Day adjustment (solar-hour rebate and peak surcharge)", in_window_units, "kWh",
            tod_amount, rules.tod)

    # 5–6. demand charge and excess-demand penalty
    if rules.demand is not None:
        d = rules.demand.body
        cd = profile.contract_demand_kva
        md = max_demand_kva if max_demand_kva is not None else (
            max(hourly_import_kwh, default=0.0) / profile.base_power_factor)
        billing_demand = max(md, cd * d.billing_floor_pct / 100.0)
        if md > cd * (1 + d.excess_tolerance_pct / 100.0):
            add("demand", "Demand charge on contract demand", cd, "kVA", cd * d.rate_inr_per_kva, rules.demand)
            excess = md - cd
            add("excess_demand", f"Excess demand above contract demand ({d.excess_multiplier:g}x rate)", excess,
                "kVA", excess * d.rate_inr_per_kva * d.excess_multiplier, rules.demand)
        else:
            add("demand", "Demand charge on billing demand", billing_demand, "kVA",
                billing_demand * d.rate_inr_per_kva, rules.demand)

    # 7. export credit
    if export_rule is not None and exp_total > 0:
        if ideal:
            desc = "Exports valued as ideal net metering (no caps, surplus at retail rate)"
        elif export_rule.body.metering_type == "net":
            desc = "Net metering: credited units offset imports; monthly surplus settled at export rate"
        else:
            desc = f"{export_rule.body.metering_type.replace('_', ' ').title()}: exports paid at export rate"
        add("export_credit", desc, credited, "kWh", -surplus_value, export_rule)

    # 8. duty and other per-unit charges
    for r in rules.duties:
        amount = r.body.value * billed if r.body.basis == "per_kwh" else energy * r.body.value / 100.0
        add("duty", r.description or "Electricity duty", billed, "kWh", amount, r)
    for r in rules.others:
        add("other", r.body.description, billed, "kWh", r.body.rate_inr_per_kwh * billed, r)

    return Bill(month=month, lines=lines, total_inr=sum(line.amount_inr for line in lines), billed_units=billed)
