"""Property 24: What_If has no side effects. Validates: Requirements 11.5"""

from datetime import datetime, timedelta

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from app.api.routes_plans import draft_from
from app.core.advisor.what_if import WhatIfChanges, what_if
from app.core.data.profile_store import MemoryProfileStore
from app.core.models import SiteProfileInput
from app.core.plans.store_sqlite import SqlitePlanStore
from app.main import create_app

changes = st.builds(
    WhatIfChanges,
    pv_kwp=st.none() | st.floats(1, 60),
    battery_kwh=st.none(),  # battery runs 24 MILPs; covered by a dedicated example below
    shift_jobs=st.none() | st.dictionaries(st.just("borewell_pump"), st.integers(6, 16), max_size=1),
    metering_type=st.none() | st.sampled_from(["net", "gross", "net_billing"]),
    cleaning_every_days=st.none() | st.integers(3, 60),
)


@pytest.fixture(scope="module")
def world():
    profiles, plans = MemoryProfileStore(), SqlitePlanStore()
    app = create_app(profile_store=profiles, plan_store=plans)
    svc = app.state.services
    # store an edited profile and an approved plan, so there is stored state to protect
    custom = svc.registry.update_profile(
        "ajmer_school", SiteProfileInput(**svc.registry.get_profile("ajmer_school").model_dump()))
    plan = plans.create_proposed(draft_from(svc.preview("ajmer_school"), "planner", "seed"), datetime(2024, 5, 20))
    plans.approve(plan.plan_id)
    return svc, profiles, plans, custom


def _snapshot(svc, profiles, plans):
    day = svc.today + timedelta(days=1)
    return (profiles.get("ajmer_school"), [p.model_dump() for p in plans.list_for("ajmer_school", day)],
            svc.registry.get_profile("ajmer_school").model_dump())


@settings(max_examples=100, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(changes)
def test_property_24_what_if_leaves_store_unchanged(world, ch):
    svc, profiles, plans, _ = world
    before = _snapshot(svc, profiles, plans)
    what_if(svc, "ajmer_school", ch)
    assert _snapshot(svc, profiles, plans) == before


def test_battery_what_if_leaves_store_unchanged(world):
    svc, profiles, plans, _ = world
    before = _snapshot(svc, profiles, plans)
    what_if(svc, "ajmer_school", WhatIfChanges(battery_kwh=12))
    assert _snapshot(svc, profiles, plans) == before
