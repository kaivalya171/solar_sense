"""Property 23: Replan and warning triggers match thresholds. Validates: Requirements 10.5, 10.6"""

import math
from datetime import UTC, date, datetime

from hypothesis import given
from hypothesis import strategies as st

from app.core.models import PlanHourly
from app.core.optimizer.milp import PlanInput, PlanResult, plan_day, tan_phi
from app.core.plans.monitor import Monitor
from app.core.plans.notifier import Notifier
from app.core.plans.store import PlanDraft
from app.core.plans.store_sqlite import SqlitePlanStore

DAY = date(2024, 5, 21)
NOW = datetime(2024, 5, 21, 9, tzinfo=UTC)
hours24 = lambda lo, hi: st.lists(st.floats(lo, hi).map(lambda x: round(x, 2)), min_size=24, max_size=24)  # noqa: E731


@given(planned_pv=hours24(0, 20), forecast=hours24(0, 20), base=hours24(0, 15), cd=st.floats(5, 30),
       pf=st.floats(0.8, 1.0), now_hour=st.integers(0, 22))
def test_property_23_triggers(planned_pv, forecast, base, cd, pf, now_hour):
    rate = [8.0] * 24
    inp = PlanInput("s", DAY, planned_pv, base, [], None, cd, pf, rate, rate, [math.inf] * 24)
    tb = tan_phi(pf)
    imp = [max(base[h] - planned_pv[h], 0.0) for h in range(24)]
    hourly = PlanHourly(pv_kwh=planned_pv, base_kwh=base, jobs_kwh=[0.0] * 24, import_kwh=imp,
                        export_kwh=[0.0] * 24, charge_kwh=[0.0] * 24, discharge_kwh=[0.0] * 24, soc_kwh=[0.0] * 24,
                        curtail_kwh=[0.0] * 24, apparent_kva=[math.hypot(imp[h], base[h] * tb) for h in range(24)])
    store = SqlitePlanStore()
    plan = store.create_proposed(PlanDraft(site_id="s", day=DAY, origin="planner", job_starts={}, hourly=hourly,
                                           plan_cost_inr=0, baseline_cost_inr=0), NOW)
    store.approve(plan.plan_id)
    monitor = Monitor(store, Notifier(store), lambda: DAY, lambda _s: list(forecast), lambda _s: inp)

    out = monitor.hourly_check("s", now_hour, NOW)

    rest = range(now_hour + 1, 24)
    p, f = sum(planned_pv[h] for h in rest), sum(forecast[h] for h in rest)
    dev = abs(f - p) / p if p > 0 else 0.0
    assert math.isclose(out.deviation, dev, rel_tol=1e-9, abs_tol=1e-12)
    from dataclasses import replace

    feasible = isinstance(plan_day(replace(inp, pv_kwh=list(forecast), first_hour=now_hour + 1, prior=hourly)),
                          PlanResult)
    assert (out.replan is not None) == (dev > 0.15 and feasible)
    if out.replan is not None:
        assert out.replan.state == "Proposed"
    assert store.approved_for("s", DAY).plan_id == plan.plan_id

    expected_hours = [h for h in rest
                      if math.hypot(max(base[h] - forecast[h], 0.0), base[h] * tb) > 0.9 * cd]
    assert [w.hour for w in out.warnings] == expected_hours
