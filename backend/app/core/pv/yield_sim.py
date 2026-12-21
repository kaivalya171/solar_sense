"""Clean hourly AC energy and the combined clean/soiled simulation (Requirements 5.1–5.3, 5.7).

Stored irradiance is the mean over the preceding hour, so solar position is taken at the
middle of each hour (timestamp minus 30 minutes).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

import numpy as np
import pandas as pd
import pvlib

from app.core.models import PVSystem

ALBEDO = 0.25  # dry, light-coloured ground and rooftops
GAMMA_PDC = -0.004  # 1/°C, crystalline silicon
DC_AC_RATIO = 1.1
INVERTER_EFFICIENCY = 0.96


def plane_of_array(frame: pd.DataFrame, lat: float, lon: float, pv: PVSystem) -> pd.Series:
    mid = frame.index - pd.Timedelta(minutes=30)
    sp = pvlib.solarposition.get_solarposition(mid, lat, lon)
    dni_extra = pvlib.irradiance.get_extra_radiation(mid)
    poa = pvlib.irradiance.get_total_irradiance(
        surface_tilt=pv.tilt_deg, surface_azimuth=pv.azimuth_deg,
        solar_zenith=sp["apparent_zenith"].to_numpy(), solar_azimuth=sp["azimuth"].to_numpy(),
        dni=frame["dni"].to_numpy(), ghi=frame["ghi"].to_numpy(), dhi=frame["dhi"].to_numpy(),
        dni_extra=dni_extra.to_numpy(), albedo=ALBEDO, model="haydavies",
    )["poa_global"]
    poa = np.nan_to_num(np.asarray(poa, dtype=float), nan=0.0)
    poa[(sp["apparent_zenith"].to_numpy() >= 90) | (frame["ghi"].to_numpy() <= 0)] = 0.0
    return pd.Series(np.clip(poa, 0, None), index=frame.index)


def ac_from_poa(poa_w_m2: pd.Series, temp_air: pd.Series, wind_speed: pd.Series, pv: PVSystem) -> pd.Series:
    """Hourly AC energy in kWh from plane-of-array irradiance (temperature and system losses included)."""
    temp_cell = pvlib.temperature.faiman(poa_w_m2, temp_air, wind_speed)
    pdc0 = pv.kwp * 1000.0
    pdc = pvlib.pvsystem.pvwatts_dc(poa_w_m2, temp_cell, pdc0=pdc0, gamma_pdc=GAMMA_PDC)
    pdc = pdc * (1 - pv.system_loss_pct / 100.0)
    pac = pvlib.inverter.pvwatts(pdc, pdc0=pdc0 / DC_AC_RATIO / INVERTER_EFFICIENCY, eta_inv_nom=INVERTER_EFFICIENCY)
    return pd.Series(np.clip(np.nan_to_num(np.asarray(pac, dtype=float)), 0, None) / 1000.0, index=poa_w_m2.index)


def clean_ac_energy(frame: pd.DataFrame, lat: float, lon: float, pv: PVSystem) -> pd.Series:
    poa = plane_of_array(frame, lat, lon, pv)
    return ac_from_poa(poa, frame["temp_air"], frame["wind_speed"], pv)


@dataclass(frozen=True)
class YieldResult:
    clean_kwh: pd.Series
    soiling_ratio: pd.Series
    soiled_kwh: pd.Series

    def monthly(self) -> list[dict]:
        clean = self.clean_kwh.groupby(self.clean_kwh.index.month).sum()
        soiled = self.soiled_kwh.groupby(self.soiled_kwh.index.month).sum()
        return [{"month": int(m), "clean_kwh": float(clean[m]), "soiled_kwh": float(soiled[m])} for m in clean.index]


def simulate(frame: pd.DataFrame, lat: float, lon: float, pv: PVSystem,
             cleaning_hours: Sequence[datetime] = (), initial_mass_g_m2: float = 0.0) -> YieldResult:
    from app.core.pv.soiling import soiling_ratio_from_register

    clean = clean_ac_energy(frame, lat, lon, pv)
    ratio = soiling_ratio_from_register(frame, pv, cleaning_hours, initial_mass_g_m2)
    return YieldResult(clean, ratio, clean * ratio)
