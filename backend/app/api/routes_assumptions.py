from fastapi import APIRouter

from app.core.data.assumptions import get_register

router = APIRouter(tags=["assumptions"])


def unverified_rules() -> list[dict]:
    """Every Tariff_Rule whose Citation is not verified (filled in by the Tariff_Book, task 2.3)."""
    try:
        from app.core.data.tariff_book import get_tariff_book
    except ImportError:
        return []
    book = get_tariff_book()
    out = []
    for cat in book.categories:
        for rule in cat.rules:
            if not rule.citation.verified:
                out.append({
                    "rule_id": rule.rule_id,
                    "category": cat.code,
                    "kind": rule.kind,
                    "description": rule.description,
                    "value": rule.body.model_dump() if hasattr(rule.body, "model_dump")
                    else [b.model_dump() for b in rule.body],
                    "check_source": f"{rule.citation.document}, {rule.citation.clause}",
                })
    return out


@router.get("/assumptions")
def list_assumptions() -> dict:
    return {
        "assumptions": [a.model_dump() for a in get_register().all()],
        "unverified_rules": unverified_rules(),
    }
