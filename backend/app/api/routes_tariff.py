from fastapi import APIRouter, Request
from pydantic import BaseModel

from app.core.billing.rules import select_rules
from app.core.data.tariff_book import get_tariff_book
from app.deps import confirmed_profile

router = APIRouter(tags=["tariff"])


@router.get("/tariff/rules")
def tariff_rules(site_id: str, request: Request) -> dict:
    return select_rules(confirmed_profile(request, site_id), get_tariff_book()).to_json()


class ExplainRequest(BaseModel):
    site_id: str


@router.post("/tariff/explain")
def tariff_explain(body: ExplainRequest, request: Request) -> dict:
    from app.agents.rules_agent import explain_rules
    from app.api.routes_bill_extract import require_llm

    require_llm(request)
    rules = select_rules(confirmed_profile(request, body.site_id), get_tariff_book()).to_json()
    out = explain_rules(request.app.state.model_factory("rules"), rules)
    return {"text": out.text, "status": out.status}
