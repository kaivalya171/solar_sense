import pytest

from app.core.data.tariff_book import (
    TariffBookInvalid,
    dump_tariff_book,
    get_tariff_book,
    parse_tariff_book,
)


def test_tariff_file_loads_with_both_categories():
    book = get_tariff_book()
    assert {c.code for c in book.categories} == {"DS", "NDS"}
    for cat in book.categories:
        kinds = {r.kind for r in cat.rules}
        assert {"fixed", "energy", "tod", "export", "duty"} <= kinds
        assert {r.body.metering_type for r in cat.rules if r.kind == "export"} == {"net", "gross", "net_billing"}
    nds = next(c for c in book.categories if c.code == "NDS")
    assert any(r.kind == "demand" for r in nds.rules)


def test_duplicate_rule_ids_rejected():
    text = dump_tariff_book(get_tariff_book()).replace('"DS-DUTY"', '"DS-FIXED"')
    with pytest.raises(TariffBookInvalid):
        parse_tariff_book(text)


def test_gap_in_slabs_rejected():
    text = dump_tariff_book(get_tariff_book()).replace('"from_units": 150.0', '"from_units": 160.0', 1)
    with pytest.raises(TariffBookInvalid):
        parse_tariff_book(text)


def test_assumptions_endpoint_lists_unverified_rules(client):
    body = client.get("/assumptions").json()
    ids = {r["rule_id"] for r in body["unverified_rules"]}
    expected = {r.rule_id for c in get_tariff_book().categories for r in c.rules if not r.citation.verified}
    assert ids == expected and len(ids) > 0
    assert all(r["check_source"] for r in body["unverified_rules"])
