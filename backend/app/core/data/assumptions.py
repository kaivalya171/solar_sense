"""Assumption_Register loader (Requirement 12.5)."""

from functools import lru_cache
from pathlib import Path

import yaml

from app.config import get_settings
from app.core.models import Assumption


class AssumptionRegister:
    def __init__(self, entries: list[Assumption]):
        self._by_key = {a.key: a for a in entries}
        if len(self._by_key) != len(entries):
            raise ValueError("duplicate assumption keys")

    @classmethod
    def load(cls, path: Path) -> "AssumptionRegister":
        raw = yaml.safe_load(path.read_text()) or []
        return cls([Assumption.model_validate(item) for item in raw])

    def get(self, key: str) -> Assumption:
        return self._by_key[key]

    def value(self, key: str):
        return self._by_key[key].value

    def all(self) -> list[Assumption]:
        return list(self._by_key.values())


@lru_cache
def get_register() -> AssumptionRegister:
    return AssumptionRegister.load(get_settings().data_dir / "assumptions.yaml")
