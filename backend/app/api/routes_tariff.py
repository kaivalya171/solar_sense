from fastapi import APIRouter, Request

from app.core.billing.rules import select_rules
from app.core.data.tariff_book import get_tariff_book
from app.deps import confirmed_profile

router = APIRouter(tags=["tariff"])


@router.get("/tariff/rules")
def tariff_rules(site_id: str, request: Request) -> dict:
    return select_rules(confirmed_profile(request, site_id), get_tariff_book()).to_json()
