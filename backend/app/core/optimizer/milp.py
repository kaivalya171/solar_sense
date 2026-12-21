"""Day-ahead MILP for Deferrable_Jobs and the battery under Contract_Demand (Requirements 8.1–8.9, 9.1–9.6).

Hours h in [first_hour, 24). Energy per hour (kWh) equals average power (kW) for that hour.
Apparent power is bounded linearly: import_h + Q_h <= CD, which implies sqrt(import_h^2 + Q_h^2) <= CD.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from datetime import date

import pulp

from app.core.models import Battery, Job, PlanHourly

H24 = range(24)
SOLVER_TIME_LIMIT_S = 8
MIP_GAP = 1e-4


@dataclass(frozen=True)
class PlanInput:
    site_id: str
    day: date
    pv_kwh: list[float]
    base_kwh: list[float]
    jobs: list[Job]
    battery: Battery | None
    contract_demand_kva: float
    base_power_factor: float
    import_rate: list[float]
    export_rate: list[float]
    export_cap_kwh: list[float]
    solar_hours: frozenset[int] = frozenset()
    initial_soc_kwh: float | None = None
    fixed_starts: dict[str, int] = field(default_factory=dict)  # jobs already started (replans)
    first_hour: int = 0
    prior: PlanHourly | None = None  # hours before first_hour are copied from here (replans)


@dataclass(frozen=True)
class PlanResult:
    site_id: str
    day: date
    job_starts: dict[str, int]
    hourly: PlanHourly
    plan_cost_inr: float
    baseline_cost_inr: float
    shifted_energy_kwh: float
    contract_demand_kva: float
    wear_cost_inr_per_kwh: float | None
    status: str
    jobs: list[Job]

    def to_json(self) -> dict:
        return {"feasible": True, "site_id": self.site_id, "day": self.day.isoformat(),
                "job_starts": self.job_starts, "jobs": [j.model_dump() for j in self.jobs],
                "hourly": self.hourly.model_dump(), "plan_cost_inr": self.plan_cost_inr,
                "baseline_cost_inr": self.baseline_cost_inr, "shifted_energy_kwh": self.shifted_energy_kwh,
                "contract_demand_kva": self.contract_demand_kva,
                "wear_cost_inr_per_kwh": self.wear_cost_inr_per_kwh, "status": self.status}


@dataclass(frozen=True)
class Infeasible:
    min_contract_demand_kva: float

    def to_json(self) -> dict:
        return {"feasible": False, "min_contract_demand_kva": self.min_contract_demand_kva,
                "message": f"No schedule fits under the contract demand. The smallest contract demand that "
                           f"allows a plan is {self.min_contract_demand_kva:.1f} kVA."}


def tan_phi(pf: float) -> float:
    return math.tan(math.acos(min(max(pf, 1e-6), 1.0)))


def feasible_starts(job: Job, first_hour: int) -> list[int]:
    return [s for s in range(max(job.window_start, first_hour), job.window_end - job.duration_h + 1)]


def _on(job: Job, start: int) -> list[float]:
    return [1.0 if start <= h < start + job.duration_h else 0.0 for h in H24]


def jobs_profile(jobs: list[Job], starts: dict[str, int]) -> tuple[list[float], list[float]]:
    """Active (kWh) and reactive (kvarh) energy of the jobs at the given starts."""
    p, q = [0.0] * 24, [0.0] * 24
    for j in jobs:
        on = _on(j, starts[j.job_id])
        for h in H24:
            p[h] += j.kw * on[h]
            q[h] += j.kw * tan_phi(j.power_factor) * on[h]
    return p, q


def _cost(inp: PlanInput, imp: list[float], exp: list[float], dis: list[float], wear: float) -> float:
    return sum(imp[h] * inp.import_rate[h] - exp[h] * inp.export_rate[h] + wear * dis[h] for h in H24)


def _shifted(inp: PlanInput, starts: dict[str, int]) -> float:
    def solar_energy(st: dict[str, int]) -> float:
        p, _ = jobs_profile(inp.jobs, st)
        return sum(p[h] for h in inp.solar_hours)

    return solar_energy(starts) - solar_energy({j.job_id: j.usual_start for j in inp.jobs})


@dataclass(frozen=True)
class BaselineResult:
    hourly: PlanHourly
    cost_inr: float
    respects_contract_demand: bool


def baseline(inp: PlanInput) -> BaselineResult:
    """Every job at its usual start, battery idle, PV first, then export up to the cap, then curtail."""
    starts = {j.job_id: j.usual_start for j in inp.jobs}
    jp, jq = jobs_profile(inp.jobs, starts)
    tb = tan_phi(inp.base_power_factor)
    soc0 = _soc0(inp)
    imp, exp, cur, kva, linear = [], [], [], [], []
    for h in H24:
        load = inp.base_kwh[h] + jp[h]
        surplus = inp.pv_kwh[h] - load
        i = max(-surplus, 0.0)
        e = min(max(surplus, 0.0), inp.export_cap_kwh[h])
        imp.append(i)
        exp.append(e)
        cur.append(max(surplus, 0.0) - e)
        q = inp.base_kwh[h] * tb + jq[h]
        kva.append(math.hypot(i, q))
        linear.append(i + q)
    hourly = PlanHourly(pv_kwh=list(inp.pv_kwh), base_kwh=list(inp.base_kwh), jobs_kwh=jp, import_kwh=imp,
                        export_kwh=exp, charge_kwh=[0.0] * 24, discharge_kwh=[0.0] * 24, soc_kwh=[soc0] * 24,
                        curtail_kwh=cur, apparent_kva=kva)
    hourly = _with_prior(inp, hourly)
    ok = all(linear[h] <= inp.contract_demand_kva + 1e-9 for h in range(inp.first_hour, 24))
    return BaselineResult(hourly, _cost(inp, hourly.import_kwh, hourly.export_kwh, hourly.discharge_kwh, 0.0), ok)


def _soc0(inp: PlanInput) -> float:
    if inp.battery is None:
        return 0.0
    return inp.initial_soc_kwh if inp.initial_soc_kwh is not None else inp.battery.initial_soc_kwh


def _with_prior(inp: PlanInput, hourly: PlanHourly) -> PlanHourly:
    if inp.prior is None or inp.first_hour == 0:
        return hourly
    data = hourly.model_dump()
    prior = inp.prior.model_dump()
    for key in data:
        data[key] = prior[key][: inp.first_hour] + data[key][inp.first_hour:]
    return PlanHourly(**data)


def useful_battery(inp: PlanInput) -> Battery | None:
    """A battery whose wear cost per kWh exceeds every import and export rate can never lower the
    day's cost (each discharged kWh saves at most the highest rate), so it stays idle (Requirement 9.5)."""
    bat = inp.battery
    if bat is None:
        return None
    top = max(max(inp.import_rate[inp.first_hour:]), max(inp.export_rate[inp.first_hour:]))
    return None if bat.wear_cost_inr_per_kwh > top else bat


def _build(inp: PlanInput, slack: bool) -> tuple[pulp.LpProblem, dict]:
    hs = range(inp.first_hour, 24)
    prob = pulp.LpProblem("solarsense_day_ahead", pulp.LpMinimize)
    v = lambda name, **kw: {h: prob.add_variable(f"{name}_{h}", lowBound=0, **kw) for h in hs}  # noqa: E731
    imp, exp, cur = v("imp"), v("exp"), v("cur")
    # Importing and exporting in the same hour only pays (or ties) when an export is worth at
    # least as much as an import; forbid degenerate simultaneous flow with grid-mode binaries.
    need_grid_mode = any(inp.export_rate[h] >= inp.import_rate[h] - 1e-9 for h in hs)
    grid_mode = v("grid", cat="Binary") if need_grid_mode else None
    bat = useful_battery(inp)
    if bat is not None:
        ch, dis, soc = v("ch", upBound=bat.max_power_kw), v("dis", upBound=bat.max_power_kw), v("soc")
        bat_mode = v("bat", cat="Binary")
    starts: dict[str, dict[int, pulp.LpVariable]] = {}
    fixed_p, fixed_q = jobs_profile([j for j in inp.jobs if j.job_id in inp.fixed_starts], inp.fixed_starts)
    for j in inp.jobs:
        if j.job_id in inp.fixed_starts:
            continue
        options = feasible_starts(j, inp.first_hour)
        if not options:
            raise ValueError(f"job {j.job_id} has no start left in its window")
        starts[j.job_id] = {s: prob.add_variable(f"start_{j.job_id}_{s}", cat="Binary") for s in options}
        prob += pulp.lpSum(starts[j.job_id].values()) == 1, f"once_{j.job_id}"
    sigma = prob.add_variable("sigma", lowBound=0) if slack else None
    tb = tan_phi(inp.base_power_factor)
    jobs_by_id = {j.job_id: j for j in inp.jobs}
    job_p, job_q = {}, {}
    for h in hs:
        on_terms = [(jobs_by_id[jid], var) for jid, opts in starts.items() for s, var in opts.items()
                    if s <= h < s + jobs_by_id[jid].duration_h]
        job_p[h] = pulp.lpSum(j.kw * var for j, var in on_terms) + fixed_p[h]
        job_q[h] = pulp.lpSum(j.kw * tan_phi(j.power_factor) * var for j, var in on_terms) + fixed_q[h]
        supply = inp.pv_kwh[h] + imp[h] + (dis[h] if bat else 0)
        demand = inp.base_kwh[h] + job_p[h] + exp[h] + cur[h] + (ch[h] if bat else 0)
        prob += supply == demand, f"balance_{h}"
        rhs = inp.contract_demand_kva + (sigma if slack else 0)
        prob += imp[h] + inp.base_kwh[h] * tb + job_q[h] <= rhs, f"cd_{h}"
        if grid_mode is not None:
            m_imp = inp.contract_demand_kva + (1e4 if slack else 0)
            prob += imp[h] <= m_imp * grid_mode[h], f"imp_mode_{h}"
            m_exp = inp.pv_kwh[h] + (bat.max_power_kw if bat else 0) + 1e-6
            prob += exp[h] <= m_exp * (1 - grid_mode[h]), f"exp_mode_{h}"
        if math.isfinite(inp.export_cap_kwh[h]):
            prob += exp[h] <= inp.export_cap_kwh[h], f"exp_cap_{h}"
        if bat:
            prob += ch[h] <= bat.max_power_kw * bat_mode[h], f"ch_mode_{h}"
            prob += dis[h] <= bat.max_power_kw * (1 - bat_mode[h]), f"dis_mode_{h}"
            prev = soc[h - 1] if h > inp.first_hour else _soc0(inp)
            prob += soc[h] == prev + bat.eta_charge * ch[h] - dis[h] * (1.0 / bat.eta_discharge), f"soc_{h}"
            prob += soc[h] >= bat.soc_min_kwh, f"soc_min_{h}"
            prob += soc[h] <= bat.soc_max_kwh, f"soc_max_{h}"
    if bat:
        prob += soc[23] >= _soc0(inp), "soc_end"
    wear = bat.wear_cost_inr_per_kwh if bat else 0.0
    cost = pulp.lpSum(imp[h] * inp.import_rate[h] - exp[h] * inp.export_rate[h]
                      + (wear * dis[h] if bat else 0) for h in hs)
    prob += (sigma * 1e6 + cost) if slack else cost
    variables = {"imp": imp, "exp": exp, "cur": cur, "starts": starts, "sigma": sigma, "job_p": job_p}
    if bat:
        variables.update(ch=ch, dis=dis, soc=soc)
    return prob, variables


def _solve(prob: pulp.LpProblem):
    # HiGHS presolve returned a wrong "optimal" objective on a small big-M instance
    # (see Implementation Notes); the day-ahead model is small, so presolve stays off.
    return prob.solve(pulp.HiGHS(msg=False, timeLimit=SOLVER_TIME_LIMIT_S, gapRel=MIP_GAP, presolve="off"))


def _val(x) -> float:
    value = pulp.value(x)
    return float(value) if value is not None else 0.0


def plan_day(inp: PlanInput) -> PlanResult | Infeasible:
    prob, var = _build(inp, slack=False)
    stats = _solve(prob)
    optimal = stats.status == pulp.LpSolveStatus.Optimal
    if not (optimal or stats.has_solution):
        slack_prob, svar = _build(inp, slack=True)
        _solve(slack_prob)
        return Infeasible(min_contract_demand_kva=inp.contract_demand_kva + _val(svar["sigma"]))
    starts = dict(inp.fixed_starts)
    for jid, opts in var["starts"].items():
        starts[jid] = max(opts, key=lambda s: _val(opts[s]))
    hs = range(inp.first_hour, 24)
    get = lambda key: [_val(var[key][h]) if h in hs and key in var else 0.0 for h in H24]  # noqa: E731
    imp, exp, cur = get("imp"), get("exp"), get("cur")
    ch, dis = get("ch"), get("dis")
    soc0 = _soc0(inp)
    soc = [(_val(var["soc"][h]) if "soc" in var and h in hs else soc0) for h in H24]
    jp, jq = jobs_profile(inp.jobs, starts)
    tb = tan_phi(inp.base_power_factor)
    kva = [math.hypot(imp[h], inp.base_kwh[h] * tb + jq[h]) for h in H24]
    hourly = _with_prior(inp, PlanHourly(pv_kwh=list(inp.pv_kwh), base_kwh=list(inp.base_kwh), jobs_kwh=jp,
                                         import_kwh=imp, export_kwh=exp, charge_kwh=ch, discharge_kwh=dis,
                                         soc_kwh=soc, curtail_kwh=cur, apparent_kva=kva))
    wear = inp.battery.wear_cost_inr_per_kwh if inp.battery else None
    cost = _cost(inp, hourly.import_kwh, hourly.export_kwh, hourly.discharge_kwh, wear or 0.0)
    base = baseline(inp)
    solver_status = "optimal" if optimal else "time_limit"
    if base.respects_contract_demand and cost > base.cost_inr:  # never return a plan worse than the baseline
        starts = {j.job_id: j.usual_start for j in inp.jobs}
        hourly, cost, solver_status = base.hourly, base.cost_inr, "baseline"
    return PlanResult(inp.site_id, inp.day, starts, hourly, cost, base.cost_inr, _shifted(inp, starts),
                      inp.contract_demand_kva, wear, solver_status, list(inp.jobs))


def with_overrides(inp: PlanInput, **changes) -> PlanInput:
    return replace(inp, **changes)
