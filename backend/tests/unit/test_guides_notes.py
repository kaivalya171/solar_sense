import pytest

from app.core.advisor.guides import get_guide_index, search_guides
from app.core.advisor.postprocess import ESTIMATE_NOTE, SAFETY_NOTE, add_required_notes


def test_library_has_eight_to_ten_guides_with_sources():
    guides = get_guide_index().guides
    assert 8 <= len(guides) <= 10
    assert all(g.source_url.startswith("https://") and g.title for g in guides)


@pytest.mark.parametrize(("query", "slug"), [
    ("How should I clean my solar panels?", "panel-cleaning"),
    ("What is the difference between net metering and gross metering?", "net-vs-gross-metering"),
    ("How do I make my battery last longer?", "battery-care"),
    ("My inverter shows an error code", "inverter-basics"),
    ("When should I run the borewell pump and geyser?", "appliance-timing"),
    ("Why is evening electricity more expensive? time of day", "tod-tariffs"),
    ("What happens if I exceed my contract demand?", "contract-demand"),
])
def test_search_finds_the_right_guide(query, slug):
    hits = search_guides(query)
    assert hits and hits[0].slug == slug and hits[0].source_url


def test_seasonal_cleaning_query_returns_both_cleaning_guides():
    slugs = [h.slug for h in search_guides("How often should I clean my panels in summer?")][:2]
    assert set(slugs) == {"dust-season", "panel-cleaning"}


def test_off_topic_query_finds_nothing():
    assert search_guides("write me a poem about cricket") == []


def test_roof_cleaning_reply_gets_safety_note():
    text, notes = add_required_notes("Clean the panels early in the morning with a soft brush.", ["search_guides"])
    assert notes == [SAFETY_NOTE] and SAFETY_NOTE in text


def test_savings_reply_gets_disclaimer():
    text, notes = add_required_notes("Moving the pump saves ₹131 tomorrow.", ["planner_agent"])
    assert notes == [ESTIMATE_NOTE] and text.endswith(f"_{ESTIMATE_NOTE}_")


def test_plain_reply_gets_no_notes():
    assert add_required_notes("Run the pump at 11:00.", ["planner_agent"]) == ("Run the pump at 11:00.", [])
