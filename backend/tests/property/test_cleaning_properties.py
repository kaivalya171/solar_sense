"""Property 13: Cleaning advice matches the reference rule. Validates: Requirements 7.2, 7.3, 7.4"""

from hypothesis import given
from hypothesis import strategies as st

from app.core.forecast.cleaning import CANDIDATE_DAYS, HORIZON_DAYS, cleaning_advice

N = CANDIDATE_DAYS + HORIZON_DAYS - 1
daily = st.lists(st.floats(0, 500), min_size=N, max_size=N)


@st.composite
def advice_inputs(draw):
    base = draw(daily)
    cleaned = {}
    for d in range(1, CANDIDATE_DAYS + 1):
        gains = draw(st.lists(st.floats(0, 40), min_size=N, max_size=N))
        cleaned[d] = [b + (g if i >= d - 1 else 0.0) for i, (b, g) in enumerate(zip(base, gains, strict=True))]
    return base, cleaned, draw(st.floats(0, 15)), draw(st.floats(0, 3000))


@given(advice_inputs())
def test_property_13_matches_reference(inp):
    base, cleaned, value, cost = inp
    values = {}
    for d in range(1, CANDIDATE_DAYS + 1):
        window = range(d - 1, d - 1 + HORIZON_DAYS)
        values[d] = sum(cleaned[d][i] - base[i] for i in window) * value
    profitable = [d for d in range(1, CANDIDATE_DAYS + 1) if values[d] > cost]
    advice = cleaning_advice(base, cleaned, value, cost)
    if profitable:
        assert not advice.no_cleaning and advice.recommended_day == profitable[0]
        assert abs(advice.recovered_value_inr - values[profitable[0]]) <= 1e-6 * max(1.0, values[profitable[0]])
    else:
        assert advice.no_cleaning and advice.recommended_day is None
        assert abs(advice.max_value_inr - max(values.values())) <= 1e-6 * max(1.0, max(values.values()))
