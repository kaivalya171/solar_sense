"""Tariff_Book load, validation and canonical dump (Requirements 3.4, 4.2)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from app.config import get_settings
from app.core.models import TariffBook


class TariffBookInvalid(ValueError):
    pass


def validate_book(book: TariffBook) -> TariffBook:
    seen: set[str] = set()
    for cat in book.categories:
        for rule in cat.rules:
            if rule.rule_id in seen:
                raise TariffBookInvalid(f"duplicate rule_id {rule.rule_id}")
            seen.add(rule.rule_id)
            if not rule.citation.document or not rule.citation.clause:
                raise TariffBookInvalid(f"rule {rule.rule_id} has an empty citation")
            if rule.kind == "energy":
                slabs = rule.body
                if not slabs or slabs[0].from_units != 0:
                    raise TariffBookInvalid(f"{rule.rule_id}: slabs must start at 0")
                for a, b in zip(slabs, slabs[1:], strict=False):
                    if a.to_units is None or a.to_units != b.from_units:
                        raise TariffBookInvalid(f"{rule.rule_id}: slabs must be contiguous")
                if slabs[-1].to_units is not None:
                    raise TariffBookInvalid(f"{rule.rule_id}: last slab must be open-ended")
    return book


def parse_tariff_book(text: str) -> TariffBook:
    return validate_book(TariffBook.model_validate_json(text))


def load_tariff_book(path: Path) -> TariffBook:
    return parse_tariff_book(path.read_text())


def dump_tariff_book(book: TariffBook) -> str:
    return json.dumps(book.model_dump(mode="json"), indent=2, sort_keys=True, ensure_ascii=False)


def rule_index(book: TariffBook) -> dict[str, object]:
    return {r.rule_id: r for c in book.categories for r in c.rules}


@lru_cache
def get_tariff_book() -> TariffBook:
    return load_tariff_book(get_settings().data_dir / "tariffs" / "rerc.json")
