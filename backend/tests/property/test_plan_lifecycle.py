"""Property 22: Plan lifecycle invariants. Validates: Requirements 10.1, 10.2, 10.3, 10.4"""

from datetime import UTC, date, datetime

from hypothesis import strategies as st
from hypothesis.stateful import RuleBasedStateMachine, invariant, precondition, rule

from app.core.models import PlanHourly
from app.core.plans.store import InvalidTransition, PlanDraft
from app.core.plans.store_sqlite import SqlitePlanStore

Z = [0.0] * 24
HOURLY = PlanHourly(pv_kwh=Z, base_kwh=Z, jobs_kwh=Z, import_kwh=Z, export_kwh=Z, charge_kwh=Z,
                    discharge_kwh=Z, soc_kwh=Z, curtail_kwh=Z, apparent_kva=Z)
NOW = datetime(2024, 5, 20, tzinfo=UTC)
SITES = ["a", "b"]
DAYS = [date(2024, 5, 21), date(2024, 5, 22)]


class PlanLifecycle(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.store = SqlitePlanStore()
        self.created: list[str] = []
        self.model_approved: dict[tuple[str, date], str] = {}

    def _create(self, site, day, origin):
        plan = self.store.create_proposed(PlanDraft(site_id=site, day=day, origin=origin, job_starts={},
                                                    hourly=HOURLY, plan_cost_inr=1.0, baseline_cost_inr=1.0), NOW)
        assert plan.state == "Proposed"
        assert self.store.get(plan.plan_id).state == "Proposed"
        self.created.append(plan.plan_id)

    @rule(site=st.sampled_from(SITES), day=st.sampled_from(DAYS))
    def create(self, site, day):
        self._create(site, day, "planner")

    @rule(site=st.sampled_from(SITES), day=st.sampled_from(DAYS))
    def replan(self, site, day):
        self._create(site, day, "replan")  # replans never touch the Approved plan

    @rule(site=st.sampled_from(SITES), day=st.sampled_from(DAYS))
    def advisor_propose(self, site, day):
        self._create(site, day, "advisor")

    @precondition(lambda self: self.created)
    @rule(i=st.integers(0, 10_000))
    def approve(self, i):
        pid = self.created[i % len(self.created)]
        plan = self.store.get(pid)
        try:
            self.store.approve(pid)
        except InvalidTransition:
            assert plan.state != "Proposed"
            return
        assert plan.state == "Proposed"
        self.model_approved[(plan.site_id, plan.day)] = pid

    @precondition(lambda self: self.created)
    @rule(i=st.integers(0, 10_000))
    def reject(self, i):
        pid = self.created[i % len(self.created)]
        plan = self.store.get(pid)
        try:
            self.store.reject(pid)
        except InvalidTransition:
            assert plan.state != "Proposed"
            return
        assert self.store.get(pid).state == "Rejected"

    @invariant()
    def approved_matches_model_and_is_unique(self):
        for site in SITES:
            for day in DAYS:
                plans = self.store.list_for(site, day)
                approved = [p.plan_id for p in plans if p.state == "Approved"]
                assert len(approved) <= 1
                expected = self.model_approved.get((site, day))
                assert approved == ([expected] if expected else [])
                current = self.store.approved_for(site, day)
                assert (current.plan_id if current else None) == expected


TestPlanLifecycle = PlanLifecycle.TestCase
