"""Naive_Estimate vs Real_Savings and the five-factor waterfall (Requirements 6.1–6.4).

Levels (INR per year), with r_avg = annual bill without solar / annual billed units:
  N0 naive        = kWp x naive specific yield x r_avg
  N1 clean sim    = simulated clean AC energy x r_avg
  N2 soiled sim   = simulated soiled AC energy x r_avg
  N3 slab only    = savings with ToD off and ideal net metering
  N4 slab + ToD   = savings with ToD on and ideal net metering
  N5 real         = savings under the actual tariff (Real_Savings)
Factors N0-N1 (losses), N1-N2 (soiling), N2-N3 (slab position), N3-N4 (ToD), N4-N5 (export rules)
telescope exactly to N0 - N5.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.core.billing.engine import TariffVariant, compute_bill
from app.core.billing.rules import NoMatch, RuleSelection, select_rules
from app.core.data.assumptions import get_register
from app.core.data.tariff_book import get_tariff_book
from app.core.loadprofile.builder import LoadProfile, build_load
from app.core.models import SiteProfile, YearMonth
from app.core.pv.yield_sim import YieldResult

ACTUAL = TariffVariant()
SLAB_ONLY = TariffVariant(tod_enabled=False, export_mode="ideal_net")
SLAB_TOD = TariffVariant(tod_enabled=True, export_mode="ideal_net")
ASSUMPTION_KEYS = ["naive_specific_yield_kwh_per_kwp", "average_rate_method", "cleaning_rain_threshold_mm",
                   "pm_deposition_velocity", "default_power_factor_base"]


class NoTariff(ValueError):
    pass


@dataclass(frozen=True)
class Flows:
    """Hourly grid flows for a year under PV-only operation (no battery, jobs at usual times)."""

    load: pd.Series
    pv: pd.Series
    imp: pd.Series
    exp: pd.Series


def pv_only_flows(profile: SiteProfile, load: pd.Series, pv: pd.Series) -> Flows:
    if profile.metering_type == "gross":  # all generation sold, all consumption bought
        return Flows(load, pv, load.copy(), pv.copy())
    net = load - pv
    return Flows(load, pv, net.clip(lower=0), (-net).clip(lower=0))


def annual_bills(rules: RuleSelection, profile: SiteProfile, imp: pd.Series, exp: pd.Series,
                 variant: TariffVariant) -> list[float]:
    totals = []
    for m in range(1, 13):
        mask = imp.index.month == m
        i, e = imp[mask].to_numpy(), exp[mask].to_numpy()
        md = float(i.max() / profile.base_power_factor) if len(i) else 0.0
        bill = compute_bill(rules, profile, YearMonth(year=int(imp.index[0].year), month=m), i.tolist(),
                            e.tolist(), variant=variant, max_demand_kva=md)
        totals.append(bill.total_inr)
    return totals


@dataclass(frozen=True)
class RealityResult:
    site_id: str
    levels: dict[str, float]
    factors: list[dict]
    monthly: list[dict]
    flows: Flows
    load: LoadProfile
    r_avg: float

    @property
    def naive_estimate_inr(self) -> float:
        return self.levels["N0"]

    @property
    def real_savings_inr(self) -> float:
        return self.levels["N5"]

    def to_json(self) -> dict:
        return {"site_id": self.site_id, "naive_estimate_inr": self.naive_estimate_inr,
                "real_savings_inr": self.real_savings_inr, "levels": self.levels, "factors": self.factors,
                "monthly": self.monthly, "average_rate_inr_per_kwh": self.r_avg,
                "assumption_keys": ASSUMPTION_KEYS}


def rules_for(profile: SiteProfile) -> RuleSelection:
    sel = select_rules(profile, get_tariff_book())
    if isinstance(sel, NoMatch):
        raise NoTariff(", ".join(sel.failed_fields))
    return sel


def reality(profile: SiteProfile, index: pd.DatetimeIndex, y: YieldResult) -> RealityResult:
    rules = rules_for(profile)
    load = build_load(profile, index)
    total_load = load.total_kwh
    zeros = pd.Series(0.0, index=index)
    flows = pv_only_flows(profile, total_load, y.soiled_kwh)

    def savings(variant: TariffVariant) -> tuple[float, list[float], list[float]]:
        without = annual_bills(rules, profile, total_load, zeros, variant)
        with_pv = annual_bills(rules, profile, flows.imp, flows.exp, variant)
        return sum(without) - sum(with_pv), without, with_pv

    n5, bills_without, bills_with = savings(ACTUAL)
    annual_units = float(total_load.sum())
    r_avg = sum(bills_without) / annual_units if annual_units > 0 else 0.0
    naive_yield = float(get_register().value("naive_specific_yield_kwh_per_kwp"))
    clean_kwh, soiled_kwh = float(y.clean_kwh.sum()), float(y.soiled_kwh.sum())
    levels = {
        "N0": profile.pv.kwp * naive_yield * r_avg,
        "N1": clean_kwh * r_avg,
        "N2": soiled_kwh * r_avg,
        "N3": savings(SLAB_ONLY)[0],
        "N4": savings(SLAB_TOD)[0],
        "N5": n5,
    }
    naive_kwh = profile.pv.kwp * naive_yield
    self_share = float(np.minimum(flows.load, flows.pv).sum()) / soiled_kwh if soiled_kwh else 0.0
    factors = [
        {"key": "losses", "label": "Heat and system losses", "amount_inr": levels["N0"] - levels["N1"],
         "explanation": f"Hot cells, wiring and inverter losses: the panels make {clean_kwh:,.0f} kWh a year, "
                        f"not the {naive_kwh:,.0f} kWh a simple calculator assumes."},
        {"key": "soiling", "label": "Dust soiling", "amount_inr": levels["N1"] - levels["N2"],
         "explanation": f"Desert dust between rains cuts output to {soiled_kwh:,.0f} kWh a year."},
        {"key": "slab", "label": "Slab position", "amount_inr": levels["N2"] - levels["N3"],
         "explanation": "Telescopic slabs: solar removes the costliest units first, but each unit is not worth "
                        f"the average rate of ₹{r_avg:.2f}."},
        {"key": "tod", "label": "Time-of-Day pricing", "amount_inr": levels["N3"] - levels["N4"],
         "explanation": "Solar offsets cheaper solar-hour units; the expensive evening peak units remain."},
        {"key": "export", "label": "Export rules", "amount_inr": levels["N4"] - levels["N5"],
         "explanation": f"Only {self_share:.0%} of solar is used on site; exported units earn the lower "
                        "export rate or are capped."},
    ]
    monthly = [{"month": m + 1, "bill_without_solar_inr": bills_without[m], "bill_with_solar_inr": bills_with[m]}
               for m in range(12)]
    return RealityResult(profile.site_id, levels, factors, monthly, flows, load, r_avg)
