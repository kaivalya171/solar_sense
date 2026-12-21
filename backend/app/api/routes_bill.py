from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.core.billing.engine import compute_bill
from app.core.billing.rules import NoMatch, select_rules
from app.core.data.tariff_book import get_tariff_book
from app.core.models import Bill, YearMonth
from app.deps import confirmed_profile
from app.errors import ApiError

router = APIRouter(tags=["bill"])


class ComputeBillRequest(BaseModel):
    site_id: str
    month: YearMonth
    hourly_import: list[float] = Field(min_length=24)
    hourly_export: list[float] = Field(min_length=24)
    max_demand_kva: float | None = None


@router.post("/bill/compute")
def bill_compute(body: ComputeBillRequest, request: Request) -> Bill:
    profile = confirmed_profile(request, body.site_id)
    rules = select_rules(profile, get_tariff_book())
    if isinstance(rules, NoMatch):
        raise ApiError(422, "no_tariff_match", rules.to_json()["message"], {f: "no match" for f in rules.failed_fields})
    if len(body.hourly_import) != len(body.hourly_export) or len(body.hourly_import) % 24:
        raise ApiError(422, "invalid", "Hourly series must have equal length in whole days.")
    if min(body.hourly_import) < 0 or min(body.hourly_export) < 0:
        raise ApiError(422, "invalid", "Hourly energy values must not be negative.")
    return compute_bill(rules, profile, body.month, body.hourly_import, body.hourly_export,
                        max_demand_kva=body.max_demand_kva)
