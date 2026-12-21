"""HSU dust soiling with rain and cleaning resets (Requirements 5.3–5.6).

The HSU model (Coello and Boyle 2019, pvlib.soiling.hsu) accumulates particulate mass on the
panel and maps it to a Soiling_Ratio with SR = 1 - 0.3437 * erf(0.17 * mass^0.8473), so SR never
falls below about 0.6563. SolarSense splits the year into segments at every reset hour (rain
reaching the Cleaning_Rain_Threshold within the accumulation period, or a Cleaning_Event) and runs
pvlib's model on each segment, so the ratio is exactly 1 at each reset hour.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

import numpy as np
import pandas as pd
from scipy.special import erf

from app.core.data.assumptions import get_register
from app.core.models import PVSystem

SR_MIN = 0.6563
UG_TO_G = 1e-6


def ratio_from_mass(mass_g_m2: np.ndarray | float) -> np.ndarray:
    return 1 - 0.3437 * erf(0.17 * np.power(np.asarray(mass_g_m2, dtype=float), 0.8473))


def mass_rate(pm2_5_ug: pd.Series, pm10_ug: pd.Series, tilt_deg: float, depo: dict) -> pd.Series:
    """Deposited mass per hour, g/m² (same expression pvlib uses)."""
    pm2_5 = pm2_5_ug * UG_TO_G
    pm10 = pm10_ug * UG_TO_G
    flux = (pm2_5 * depo["2_5"] + np.maximum(pm10 - pm2_5, 0.0) * depo["10"]) * np.cos(np.radians(tilt_deg))
    return flux * 3600.0


def rain_reset_mask(precip_mm: pd.Series, threshold_mm: float, accum_period_h: int) -> pd.Series:
    accumulated = precip_mm.rolling(accum_period_h, min_periods=1).sum()
    return accumulated >= threshold_mm


def soiling_ratio(frame: pd.DataFrame, pv: PVSystem, cleaning_hours: Sequence[datetime], threshold_mm: float,
                  accum_period_h: int, depo: dict | None = None, initial_mass_g_m2: float = 0.0) -> pd.Series:
    depo = depo or {"2_5": 0.0009, "10": 0.004}
    idx = frame.index
    resets = rain_reset_mask(frame["precip_mm"], threshold_mm, accum_period_h).to_numpy().copy()
    if cleaning_hours:
        clean_idx = pd.DatetimeIndex(pd.to_datetime(list(cleaning_hours)))
        if clean_idx.tz is None:
            clean_idx = clean_idx.tz_localize(idx.tz)
        resets |= idx.isin(clean_idx.tz_convert(idx.tz))

    # Mass accumulates hour by hour and is cleared at every reset hour; equivalent to running
    # pvlib.soiling.hsu on each segment between resets (checked in tests/unit/test_pv.py).
    rate = mass_rate(frame["pm2_5"].astype(float), frame["pm10"].astype(float), pv.tilt_deg, depo).to_numpy()
    mass = np.empty(len(idx))
    acc = initial_mass_g_m2
    for i in range(len(idx)):
        acc = 0.0 if resets[i] else acc + rate[i]
        mass[i] = acc
    ratio = ratio_from_mass(mass)
    return pd.Series(np.clip(ratio, SR_MIN, 1.0), index=idx)


def soiling_ratio_from_register(frame: pd.DataFrame, pv: PVSystem, cleaning_hours: Sequence[datetime] = (),
                                initial_mass_g_m2: float = 0.0) -> pd.Series:
    reg = get_register()
    return soiling_ratio(frame, pv, cleaning_hours, float(reg.value("cleaning_rain_threshold_mm")),
                         int(reg.value("rain_accum_period_h")), reg.value("pm_deposition_velocity"),
                         initial_mass_g_m2)


def mass_at_end(frame: pd.DataFrame, pv: PVSystem, cleaning_hours: Sequence[datetime] = ()) -> float:
    """Accumulated mass (g/m²) at the last hour of `frame`, after resets. Used to carry soiling forward."""
    reg = get_register()
    depo = reg.value("pm_deposition_velocity")
    resets = rain_reset_mask(frame["precip_mm"], float(reg.value("cleaning_rain_threshold_mm")),
                             int(reg.value("rain_accum_period_h"))).to_numpy().copy()
    if cleaning_hours:
        ci = pd.DatetimeIndex(pd.to_datetime(list(cleaning_hours)))
        ci = ci.tz_localize(frame.index.tz) if ci.tz is None else ci.tz_convert(frame.index.tz)
        resets |= frame.index.isin(ci)
    last = np.flatnonzero(resets)
    start = int(last[-1]) + 1 if len(last) else 0
    rate = mass_rate(frame["pm2_5"], frame["pm10"], pv.tilt_deg, depo).to_numpy()
    return float(rate[start:].sum())
