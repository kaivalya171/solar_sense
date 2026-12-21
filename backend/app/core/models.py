"""Shared domain types. Engines, plans, agents and the API all import from here."""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

Discom = Literal["JVVNL", "AVVNL"]
MeteringType = Literal["net", "gross", "net_billing"]
DOMESTIC_CATEGORIES = {"DS"}


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---------------------------------------------------------------- tariff ----


class Citation(_Model):
    document: str
    clause: str
    page: int | None = None
    quote: str
    verified: bool = False
    url: str | None = None


class Conditions(_Model):
    """A rule or category applies only when every set field matches the profile."""

    discoms: list[Discom] | None = None
    categories: list[str] | None = None
    min_sanctioned_kw: float | None = None  # inclusive
    max_sanctioned_kw: float | None = None  # exclusive
    min_contract_demand_kva: float | None = None
    max_contract_demand_kva: float | None = None
    metering_types: list[MeteringType] | None = None


class Slab(_Model):
    from_units: float
    to_units: float | None = None  # None = no upper bound
    rate_inr_per_kwh: float


class ToDWindow(_Model):
    label: Literal["peak", "solar", "normal"]
    start_hour: int = Field(ge=0, le=23)
    end_hour: int = Field(ge=0, le=24)  # exclusive; window wraps midnight when end <= start
    adjustment_kind: Literal["percent", "absolute"]
    adjustment: float  # negative = rebate; percent of energy rate, or INR/kWh

    def contains(self, hour: int) -> bool:
        if self.start_hour < self.end_hour:
            return self.start_hour <= hour < self.end_hour
        return hour >= self.start_hour or hour < self.end_hour


class FixedCharge(_Model):
    basis: Literal["per_kw", "per_kva", "per_connection"]
    rate_inr: float


class DemandRule(_Model):
    rate_inr_per_kva: float
    billing_floor_pct: float = 0.0
    excess_tolerance_pct: float = 0.0
    excess_multiplier: float = 1.0


class ExportRule(_Model):
    metering_type: MeteringType
    export_rate_inr_per_kwh: float
    cap_kind: Literal["pct_of_sanctioned", "kwh_per_month", "none"]
    cap_value: float = 0.0


class Duty(_Model):
    basis: Literal["percent_of_energy", "per_kwh"]
    value: float


class OtherCharge(_Model):
    description: str
    rate_inr_per_kwh: float


class _RuleBase(_Model):
    rule_id: str
    description: str = ""
    applies_when: Conditions = Conditions()
    citation: Citation


class FixedRule(_RuleBase):
    kind: Literal["fixed"] = "fixed"
    body: FixedCharge


class EnergyRule(_RuleBase):
    kind: Literal["energy"] = "energy"
    body: list[Slab]


class ToDRule(_RuleBase):
    kind: Literal["tod"] = "tod"
    body: list[ToDWindow]


class DemandChargeRule(_RuleBase):
    kind: Literal["demand"] = "demand"
    body: DemandRule


class ExportTariffRule(_RuleBase):
    kind: Literal["export"] = "export"
    body: ExportRule


class DutyRule(_RuleBase):
    kind: Literal["duty"] = "duty"
    body: Duty


class OtherRule(_RuleBase):
    kind: Literal["other"] = "other"
    body: OtherCharge


TariffRule = Annotated[
    FixedRule | EnergyRule | ToDRule | DemandChargeRule | ExportTariffRule | DutyRule | OtherRule,
    Field(discriminator="kind"),
]


class TariffCategory(_Model):
    code: str
    name: str
    discoms: list[Discom]
    applies_when: Conditions = Conditions()
    rules: list[TariffRule]


class TariffBook(_Model):
    version: str
    order: Citation
    categories: list[TariffCategory]


# ------------------------------------------------------------------ site ----


class Job(_Model):
    job_id: str
    name: str
    kw: float = Field(gt=0)
    duration_h: int = Field(ge=1, le=24)
    window_start: int = Field(ge=0, le=23)
    window_end: int = Field(ge=1, le=24)
    usual_start: int = Field(ge=0, le=23)
    power_factor: float = Field(default=1.0, gt=0, le=1)

    @model_validator(mode="after")
    def _window(self) -> Job:
        if self.window_start >= self.window_end:
            raise ValueError("window_start must be before window_end")
        if self.duration_h > self.window_end - self.window_start:
            raise ValueError("duration_h does not fit in the window")
        if not (self.window_start <= self.usual_start and self.usual_start + self.duration_h <= self.window_end):
            raise ValueError("usual_start must fit inside the window")
        return self


class Battery(_Model):
    usable_kwh: float = Field(gt=0)
    max_power_kw: float = Field(gt=0)
    soc_min_kwh: float = Field(ge=0)
    soc_max_kwh: float = Field(gt=0)
    eta_charge: float = Field(gt=0, le=1)
    eta_discharge: float = Field(gt=0, le=1)
    pack_cost_inr: float = Field(ge=0)
    cycle_life: int = Field(gt=0)
    initial_soc_kwh: float = Field(ge=0)

    @model_validator(mode="after")
    def _bounds(self) -> Battery:
        if not (self.soc_min_kwh <= self.initial_soc_kwh <= self.soc_max_kwh <= self.usable_kwh):
            raise ValueError("need soc_min <= initial <= soc_max <= usable")
        return self

    @property
    def wear_cost_inr_per_kwh(self) -> float:
        return self.pack_cost_inr / (self.cycle_life * self.usable_kwh)


class PVSystem(_Model):
    kwp: float = Field(gt=0)
    tilt_deg: float = Field(ge=0, le=90)
    azimuth_deg: float = Field(ge=0, lt=360)  # 180 = south
    system_loss_pct: float = Field(default=14.0, ge=0, lt=100)
    last_cleaned: date | None = None


REQUIRED_PROFILE_FIELDS = ("discom", "category", "sanctioned_kw", "metering_type", "monthly_units")


class SiteProfileInput(BaseModel):
    """Unvalidated profile as typed or extracted. `validate_profile` turns it into a SiteProfile."""

    model_config = ConfigDict(extra="ignore")

    discom: str | None = None
    category: str | None = None
    sanctioned_kw: float | None = None
    contract_demand_kva: float | None = None
    metering_type: str | None = None
    monthly_units: list[float] | None = None
    recorded_max_demand_kva: float | None = None
    pv: PVSystem | None = None
    battery: Battery | None = None
    jobs: list[Job] = []
    base_power_factor: float = 0.95
    notification_email: EmailStr | None = None


class SiteProfile(_Model):
    site_id: str
    name: str = ""
    data_site_id: str
    discom: Discom
    category: str
    sanctioned_kw: float = Field(gt=0)
    contract_demand_kva: float = Field(gt=0)
    metering_type: MeteringType
    monthly_units: list[float] = Field(min_length=12, max_length=12)
    recorded_max_demand_kva: float = Field(default=0.0, ge=0)
    pv: PVSystem
    battery: Battery | None = None
    jobs: list[Job] = []
    base_power_factor: float = Field(default=0.95, gt=0, le=1)
    notification_email: EmailStr | None = None
    confirmed: bool = False


class ProfileInvalid(Exception):
    def __init__(self, fields: dict[str, str]):
        super().__init__("; ".join(f"{k}: {v}" for k, v in fields.items()))
        self.fields = fields


def profile_defects(inp: SiteProfileInput) -> dict[str, str]:
    """Return {field: reason} for each invalid field (Requirement 2.4)."""
    defects: dict[str, str] = {}
    for name in REQUIRED_PROFILE_FIELDS:
        value = getattr(inp, name)
        if value is None or value == "":
            defects[name] = "required"
    if inp.discom not in (None, "") and inp.discom not in ("JVVNL", "AVVNL"):
        defects["discom"] = "must be JVVNL or AVVNL"
    if inp.metering_type not in (None, "") and inp.metering_type not in ("net", "gross", "net_billing"):
        defects["metering_type"] = "must be net, gross or net_billing"
    if inp.sanctioned_kw is not None and inp.sanctioned_kw <= 0:
        defects["sanctioned_kw"] = "must be positive"
    is_domestic = inp.category in DOMESTIC_CATEGORIES
    if inp.contract_demand_kva is None:
        if inp.category not in (None, "") and not is_domestic:
            defects["contract_demand_kva"] = "required for non-domestic categories"
    elif inp.contract_demand_kva <= 0:
        defects["contract_demand_kva"] = "must be positive"
    if inp.monthly_units is not None:
        if len(inp.monthly_units) < 12:
            defects["monthly_units"] = "need 12 monthly values"
        elif len(inp.monthly_units) > 12 or any(u < 0 for u in inp.monthly_units):
            defects["monthly_units"] = "need 12 non-negative values"
    if inp.pv is None:
        defects["pv"] = "required"
    return defects


def validate_profile(inp: SiteProfileInput, site_id: str, data_site_id: str, name: str = "") -> SiteProfile:
    defects = profile_defects(inp)
    if defects:
        raise ProfileInvalid(defects)
    cd = inp.contract_demand_kva
    if cd is None:  # domestic default: sanctioned kW treated as kVA (assumption domestic_cd_default)
        cd = inp.sanctioned_kw
    return SiteProfile(
        site_id=site_id,
        name=name,
        data_site_id=data_site_id,
        discom=inp.discom,  # type: ignore[arg-type]
        category=inp.category,  # type: ignore[arg-type]
        sanctioned_kw=inp.sanctioned_kw,  # type: ignore[arg-type]
        contract_demand_kva=cd,
        metering_type=inp.metering_type,  # type: ignore[arg-type]
        monthly_units=inp.monthly_units,  # type: ignore[arg-type]
        recorded_max_demand_kva=inp.recorded_max_demand_kva or 0.0,
        pv=inp.pv,  # type: ignore[arg-type]
        battery=inp.battery,
        jobs=inp.jobs,
        base_power_factor=inp.base_power_factor,
        notification_email=inp.notification_email,
        confirmed=True,
    )


# ------------------------------------------------------------- billing ----


class YearMonth(_Model):
    year: int
    month: int = Field(ge=1, le=12)


BillLineKind = Literal["fixed", "energy", "tod", "demand", "excess_demand", "export_credit", "duty", "other"]


class BillLine(_Model):
    kind: BillLineKind
    description: str
    quantity: float
    unit: str
    amount_inr: float
    rule_id: str
    citation: Citation


class Bill(_Model):
    month: YearMonth
    lines: list[BillLine]
    total_inr: float
    billed_units: float


# --------------------------------------------------------------- plans ----

PlanState = Literal["Proposed", "Approved", "Rejected", "Superseded"]


class PlanHourly(_Model):
    pv_kwh: list[float]
    base_kwh: list[float]
    jobs_kwh: list[float]
    import_kwh: list[float]
    export_kwh: list[float]
    charge_kwh: list[float]
    discharge_kwh: list[float]
    soc_kwh: list[float]
    curtail_kwh: list[float]
    apparent_kva: list[float]


class Plan(_Model):
    plan_id: str
    site_id: str
    day: date
    version: int
    state: PlanState
    origin: Literal["planner", "replan", "advisor"]
    created_at: datetime
    reason: str = ""
    job_starts: dict[str, int]
    hourly: PlanHourly
    plan_cost_inr: float
    baseline_cost_inr: float
    supersedes: str | None = None


class Alert(_Model):
    alert_id: str
    site_id: str
    kind: Literal["replan", "penalty_warning", "plan_approved"]
    message: str
    hour: int | None = None
    projected_kva: float | None = None
    plan_id: str | None = None
    created_at: datetime


class Assumption(_Model):
    key: str
    value: float | int | str | dict | list
    unit: str | None = None
    description: str
    verified: bool = False
    check_source: str
