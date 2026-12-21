"""Property 7: Rule selection is sound and complete. Validates: Requirements 3.1"""

from hypothesis import given
from hypothesis import strategies as st

from app.core.billing.rules import NoMatch, category_failures, failed_conditions, select_rules
from app.core.models import PVSystem, SiteProfile
from tests.property.strategies import tariff_books

profiles = st.builds(
    SiteProfile,
    site_id=st.just("p"),
    data_site_id=st.just("ajmer_school"),
    discom=st.sampled_from(["JVVNL", "AVVNL"]),
    category=st.sampled_from(["DS", "NDS", "X1", "X9"]),
    sanctioned_kw=st.floats(0.5, 100),
    contract_demand_kva=st.floats(0.5, 100),
    metering_type=st.sampled_from(["net", "gross", "net_billing"]),
    monthly_units=st.just([100.0] * 12),
    pv=st.just(PVSystem(kwp=3, tilt_deg=20, azimuth_deg=180)),
    confirmed=st.just(True),
)


@given(tariff_books(), profiles)
def test_selection_sound_and_complete(book, profile):
    sel = select_rules(profile, book)
    if isinstance(sel, NoMatch):
        assert sel.failed_fields
        assert all(category_failures(c, profile) for c in book.categories)
        return
    assert not category_failures(sel.category, profile)
    selected = {r.rule_id for r in sel.rules}
    for rule in sel.category.rules:
        applies = not failed_conditions(rule.applies_when, profile)
        assert (rule.rule_id in selected) == applies
