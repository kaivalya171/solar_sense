"""Build a PlanInput from a confirmed profile, its tariff rules, the forecast and the load profile."""

from __future__ import annotations

from datetime import date

from app.core.billing.engine import export_rate, hourly_export_cap_kwh, marginal_rate
from app.core.billing.rules import RuleSelection
from app.core.models import SiteProfile
from app.core.optimizer.milp import PlanInput


def solar_hours(rules: RuleSelection) -> frozenset[int]:
    if rules.tod is None:
        return frozenset()
    return frozenset(h for w in rules.tod.body if w.label == "solar" for h in range(24) if w.contains(h))


def build_plan_input(profile: SiteProfile, rules: RuleSelection, day: date, pv_kwh: list[float],
                     base_kwh: list[float], month_to_date_units: float) -> PlanInput:
    # Under gross metering all generation is sold, so no solar is available to the loads on site.
    pv = [0.0] * 24 if profile.metering_type == "gross" else list(pv_kwh)
    cap = hourly_export_cap_kwh(rules.export.body if rules.export else None, profile)
    return PlanInput(
        site_id=profile.site_id, day=day, pv_kwh=pv, base_kwh=list(base_kwh), jobs=list(profile.jobs),
        battery=profile.battery, contract_demand_kva=profile.contract_demand_kva,
        base_power_factor=profile.base_power_factor,
        import_rate=[marginal_rate(rules, month_to_date_units, h) for h in range(24)],
        export_rate=[export_rate(rules, month_to_date_units, h) for h in range(24)],
        export_cap_kwh=[cap] * 24, solar_hours=solar_hours(rules))
