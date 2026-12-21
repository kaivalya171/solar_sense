import json

import pytest
from pypdf import PdfReader

from app.config import get_settings

BILLS = get_settings().data_dir / "bills"
EXPECTED = json.loads((BILLS / "expected.json").read_text())


def test_four_bills_exist():
    assert sorted(p.name for p in BILLS.glob("*.pdf")) == sorted(EXPECTED)
    assert len(EXPECTED) == 4
    assert {v["discom"] for v in EXPECTED.values()} == {"JVVNL", "AVVNL"}
    assert {v["category"] for v in EXPECTED.values()} == {"DS", "NDS"}


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_pdf_contains_expected_values(name):
    text = PdfReader(BILLS / name).pages[0].extract_text()
    exp = EXPECTED[name]
    assert exp["discom"] in text and "SYNTHETIC SAMPLE" in text
    assert f"{exp['sanctioned_kw']:g} kW" in text
    assert f"{exp['recorded_max_demand_kva']:g} kVA" in text
    if exp["contract_demand_kva"]:
        assert f"{exp['contract_demand_kva']:g} kVA" in text
    for units in exp["monthly_units"]:
        assert f"{units:,}" in text
