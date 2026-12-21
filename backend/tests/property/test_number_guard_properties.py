"""Property 25: Number_Guard soundness. Validates: Requirements 12.2, 3.4"""

from hypothesis import assume, given
from hypothesis import strategies as st

from app.core.guard.numbers import REL_TOL, allowed_numbers, check

values = st.floats(-1e6, 1e6, allow_nan=False, allow_infinity=False)
tool_results = st.dictionaries(st.text("abcdefgh_", min_size=1, max_size=8),
                               st.one_of(values, st.lists(values, max_size=4)), min_size=1, max_size=6)


def _flatten(d):
    for v in d.values():
        yield from (v if isinstance(v, list) else [v])


def _fmt(x: float, style: int) -> str:
    if style == 0:
        return f"{x:.2f}"
    if style == 1:
        return f"₹{round(abs(x)):,}"
    if style == 2:
        return f"{x:.1f} kWh"
    return f"{round(x)}"


@given(tool_results, st.data())
def test_reply_from_tool_numbers_passes(results, data):
    nums = list(_flatten(results))
    assume(nums)
    picks = data.draw(st.lists(st.sampled_from(nums), min_size=1, max_size=5))
    styles = data.draw(st.lists(st.integers(0, 3), min_size=len(picks), max_size=len(picks)))
    reply = "Result: " + ", ".join(_fmt(x, s) for x, s in zip(picks, styles, strict=True)) + "."
    assert check(reply, allowed_numbers([results])).ok


@given(tool_results, st.floats(100, 1e7, allow_nan=False))
def test_foreign_number_fails(results, foreign):
    allowed = allowed_numbers([results])
    foreign = round(foreign, 2)
    assume(not any(abs(foreign - a) <= REL_TOL * max(abs(a), 1e-9) for a in allowed.values))
    assume(not (foreign.is_integer() and 2020 <= foreign <= 2030))
    result = check(f"You will save {foreign:.2f} per year.", allowed)
    assert not result.ok and result.offending == [foreign]
