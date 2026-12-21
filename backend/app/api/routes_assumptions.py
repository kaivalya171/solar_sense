from fastapi import APIRouter

from app.core.data.assumptions import get_register
from app.core.data.tariff_book import get_tariff_book

router = APIRouter(tags=["assumptions"])


def unverified_rules() -> list[dict]:
    """Every Tariff_Rule whose Citation is not verified (Requirement 12.7)."""
    out = []
    for cat in get_tariff_book().categories:
        for rule in cat.rules:
            if rule.citation.verified:
                continue
            body = rule.body
            value = [b.model_dump() for b in body] if isinstance(body, list) else body.model_dump()
            out.append({
                "rule_id": rule.rule_id,
                "category": cat.code,
                "kind": rule.kind,
                "description": rule.description,
                "value": value,
                "check_source": f"{rule.citation.document}, {rule.citation.clause}",
            })
    return out


@router.get("/assumptions")
def list_assumptions() -> dict:
    return {
        "assumptions": [a.model_dump() for a in get_register().all()],
        "unverified_rules": unverified_rules(),
    }
