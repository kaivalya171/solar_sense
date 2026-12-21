"""Composite operations shared by the API, the Monitor and the agents.

Layering: core engines and stores -> services -> agents and api.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

import pandas as pd

from app.config import Settings
from app.core.data.sites import TZ, SiteRegistry
from app.core.data.weather_client import WeatherClient
from app.core.forecast.tomorrow import ForecastResult, tomorrow
from app.core.models import Battery, MeteringType, SiteProfile
from app.core.optimizer.inputs import build_plan_input
from app.core.optimizer.milp import Infeasible, PlanInput, PlanResult, plan_day
from app.core.reality.service import site_reality
from app.core.reality.waterfall import RealityResult, rules_for


@dataclass
class Services:
    settings: Settings
    registry: SiteRegistry
    weather: WeatherClient

    # ------------------------------------------------------------ reality
    def reality(self, site_id: str, profile: SiteProfile | None = None) -> RealityResult:
        return site_reality(self.registry, site_id, profile)

    def value_per_kwh(self, site_id: str, profile: SiteProfile | None = None) -> float:
        r = self.reality(site_id, profile)
        pv = float(r.flows.pv.sum())
        return r.real_savings_inr / pv if pv > 0 else 0.0

    # ----------------------------------------------------------- forecast
    @property
    def today(self) -> date:
        return self.settings.demo_date

    def forecast(self, site_id: str) -> ForecastResult:
        return tomorrow(self.registry, site_id, self.today, self.weather, self.value_per_kwh(site_id))

    # ------------------------------------------------------------- plans
    def plan_input(self, site_id: str, profile: SiteProfile | None = None,
                   pv_kwh: list[float] | None = None, day: date | None = None) -> PlanInput:
        profile = profile or self.registry.confirmed_profile(site_id)
        rules = rules_for(profile)
        day = day or self.today + timedelta(days=1)
        r = self.reality(site_id, profile)
        year = r.load.base_kwh.index[0].year
        in_year = _in_year(day, year)
        start = pd.Timestamp(datetime.combine(in_year, time())).tz_localize(TZ)
        base = [float(v) for v in r.load.base_kwh.loc[start: start + pd.Timedelta(hours=23)]]
        month_start = start.replace(day=1)
        mtd = float(r.flows.imp.loc[month_start: start - pd.Timedelta(hours=1)].sum())
        if pv_kwh is None:  # Requirement 7.5: the Forecast_Agent's next-day energy is the default input
            pv_kwh = self.forecast(site_id).hourly_kwh if day == self.today + timedelta(days=1) else [
                float(v) for v in r.flows.pv.loc[start: start + pd.Timedelta(hours=23)]]
        return build_plan_input(profile, rules, day, pv_kwh, base, mtd)

    def preview(self, site_id: str, battery_pack_cost_inr: float | None = None,
                metering_type: MeteringType | None = None) -> PlanResult | Infeasible:
        profile = self.registry.confirmed_profile(site_id)
        changes: dict = {}
        if metering_type is not None:
            changes["metering_type"] = metering_type
        if battery_pack_cost_inr is not None and profile.battery is not None:
            changes["battery"] = Battery(**{**profile.battery.model_dump(), "pack_cost_inr": battery_pack_cost_inr})
        if changes:
            profile = profile.model_copy(update=changes)
        return plan_day(self.plan_input(site_id, profile))

    def shifted_energy(self, site_id: str) -> float | None:
        result = self.preview(site_id)
        return result.shifted_energy_kwh if isinstance(result, PlanResult) else None


def _in_year(d: date, year: int) -> date:
    try:
        return d.replace(year=year)
    except ValueError:
        return d.replace(year=year, day=28)
