"""Deterministic Tariff_Rule selection for a Site_Profile (Requirements 3.1, 3.6)."""

from __future__ import annotations

from dataclasses import dataclass, field

from app.core.models import (
    Conditions,
    DemandChargeRule,
    DutyRule,
    EnergyRule,
    ExportTariffRule,
    FixedRule,
    OtherRule,
    SiteProfile,
    TariffBook,
    TariffCategory,
    TariffRule,
    ToDRule,
)


def failed_conditions(cond: Conditions, profile: SiteProfile) -> list[str]:
    """Profile fields for which `cond` does not hold (empty list = applies)."""
    failed: list[str] = []
    if cond.discoms is not None and profile.discom not in cond.discoms:
        failed.append("discom")
    if cond.categories is not None and profile.category not in cond.categories:
        failed.append("category")
    if (cond.min_sanctioned_kw is not None and profile.sanctioned_kw < cond.min_sanctioned_kw) or (
        cond.max_sanctioned_kw is not None and profile.sanctioned_kw >= cond.max_sanctioned_kw
    ):
        failed.append("sanctioned_kw")
    if (cond.min_contract_demand_kva is not None and profile.contract_demand_kva < cond.min_contract_demand_kva) or (
        cond.max_contract_demand_kva is not None and profile.contract_demand_kva >= cond.max_contract_demand_kva
    ):
        failed.append("contract_demand_kva")
    if cond.metering_types is not None and profile.metering_type not in cond.metering_types:
        failed.append("metering_type")
    return failed


def category_failures(cat: TariffCategory, profile: SiteProfile) -> list[str]:
    failed = [] if profile.discom in cat.discoms else ["discom"]
    return failed + [f for f in failed_conditions(cat.applies_when, profile) if f not in failed]


@dataclass(frozen=True)
class RuleSelection:
    category: TariffCategory
    rules: list[TariffRule] = field(default_factory=list)

    def _of(self, cls):
        return [r for r in self.rules if isinstance(r, cls)]

    @property
    def fixed(self) -> list[FixedRule]:
        return self._of(FixedRule)

    @property
    def energy(self) -> EnergyRule:
        return self._of(EnergyRule)[0]

    @property
    def tod(self) -> ToDRule | None:
        found = self._of(ToDRule)
        return found[0] if found else None

    @property
    def demand(self) -> DemandChargeRule | None:
        found = self._of(DemandChargeRule)
        return found[0] if found else None

    @property
    def export(self) -> ExportTariffRule | None:
        found = self._of(ExportTariffRule)
        return found[0] if found else None

    @property
    def duties(self) -> list[DutyRule]:
        return self._of(DutyRule)

    @property
    def others(self) -> list[OtherRule]:
        return self._of(OtherRule)

    def to_json(self) -> dict:
        return {
            "matched": True,
            "category": self.category.code,
            "category_name": self.category.name,
            "rules": [
                {"rule_id": r.rule_id, "kind": r.kind, "description": r.description,
                 "body": [b.model_dump() for b in r.body] if isinstance(r.body, list) else r.body.model_dump(),
                 "citation": r.citation.model_dump()}
                for r in self.rules
            ],
        }


@dataclass(frozen=True)
class NoMatch:
    failed_fields: list[str]

    def to_json(self) -> dict:
        return {"matched": False, "failed_fields": self.failed_fields,
                "message": "No tariff category matches this profile. Check: " + ", ".join(self.failed_fields)}


def select_rules(profile: SiteProfile, book: TariffBook) -> RuleSelection | NoMatch:
    best: list[str] | None = None
    for cat in book.categories:
        failed = category_failures(cat, profile)
        if not failed:
            rules = [r for r in cat.rules if not failed_conditions(r.applies_when, profile)]
            return RuleSelection(category=cat, rules=rules)
        # Prefer the category the profile claims, then the one with the fewest failures.
        rank = ("category" in failed, len(failed))
        if best is None or rank < ("category" in best, len(best)):
            best = failed
    return NoMatch(failed_fields=best or ["category"])
