"""Hourly load from 12 months of billed units and appliance templates (Requirement 6.5).

Each month's base load is scaled so that base plus Deferrable_Jobs (at their usual start hours)
equals the billed units for that month exactly.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.core.loadprofile.templates import template_for
from app.core.models import Job, SiteProfile


class ProfileInconsistent(ValueError):
    def __init__(self, month: int, units: float, job_kwh: float):
        super().__init__(f"Month {month}: deferrable jobs need {job_kwh:.0f} kWh but only {units:.0f} units were billed.")
        self.month = month


@dataclass(frozen=True)
class LoadProfile:
    base_kwh: pd.Series
    jobs_kwh: pd.Series  # all Deferrable_Jobs at their usual start hours

    @property
    def total_kwh(self) -> pd.Series:
        return self.base_kwh + self.jobs_kwh


def job_day_profile(jobs: Sequence[Job], starts: dict[str, int] | None = None) -> np.ndarray:
    """24-hour kWh profile of the jobs run once each at the given (default: usual) start hours."""
    day = np.zeros(24)
    for j in jobs:
        s = (starts or {}).get(j.job_id, j.usual_start)
        day[s: s + j.duration_h] += j.kw
    return day


def build_load(profile: SiteProfile, index: pd.DatetimeIndex) -> LoadProfile:
    hours = np.asarray(index.hour)
    weekend = np.asarray(index.day_of_week) >= 5
    months = np.asarray(index.month)
    job_day = job_day_profile(profile.jobs)
    jobs = job_day[hours]
    shape = np.where(weekend, np.asarray(template_for(profile.category, True))[hours],
                     np.asarray(template_for(profile.category, False))[hours])
    base = np.zeros(len(index))
    for m in range(1, 13):
        mask = months == m
        if not mask.any():
            continue
        units = profile.monthly_units[m - 1]
        job_kwh = float(jobs[mask].sum())
        base_kwh = units - job_kwh
        if base_kwh < 0:
            raise ProfileInconsistent(m, units, job_kwh)
        base[mask] = shape[mask] / shape[mask].sum() * base_kwh
    return LoadProfile(pd.Series(base, index=index), pd.Series(jobs, index=index))
