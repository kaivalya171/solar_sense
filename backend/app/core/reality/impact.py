"""Annual energy and climate impact (Requirements 13.1, 13.2).

"Reduction in grid import" is the reduction in net grid import (import minus export), so
exported solar that displaces grid generation counts under every Metering_Type.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from app.core.data.assumptions import get_register
from app.core.reality.waterfall import RealityResult


@dataclass(frozen=True)
class ImpactResult:
    site_id: str
    annual_on_site_solar_kwh: float
    annual_export_kwh: float
    annual_import_reduction_mwh: float
    co2_avoided_t: float
    emission_factor_t_per_mwh: float
    shifted_energy_kwh: float | None = None

    def to_json(self) -> dict:
        return dict(self.__dict__)


def co2_avoided_t(import_reduction_mwh: float, emission_factor: float) -> float:
    return import_reduction_mwh * emission_factor


def impact(r: RealityResult, shifted_energy_kwh: float | None = None) -> ImpactResult:
    f = r.flows
    on_site = float(np.minimum(f.load, f.pv).sum())
    exported = float((f.pv - np.minimum(f.load, f.pv)).sum())
    net_without = float(f.load.sum())
    net_with = float(f.imp.sum() - f.exp.sum())
    reduction_mwh = (net_without - net_with) / 1000.0
    ef = float(get_register().value("grid_emission_factor_t_per_mwh"))
    return ImpactResult(r.site_id, on_site, exported, reduction_mwh, co2_avoided_t(reduction_mwh, ef), ef,
                        shifted_energy_kwh)
