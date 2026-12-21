from fastapi import APIRouter, File, Request, UploadFile

from app.agents.bill_agent import MAX_BYTES, BillExtraction, BillRejected, extract_bill
from app.agents.model import llm_available
from app.errors import ApiError

router = APIRouter(tags=["bill"])


def require_llm(request: Request) -> None:
    if not request.app.state.llm_available():
        raise ApiError(503, "llm_unavailable", "AI features are unavailable right now. You can still enter the "
                                               "profile by hand.")


@router.post("/bill/extract")
async def bill_extract(request: Request, file: UploadFile = File(...)) -> BillExtraction:
    require_llm(request)
    try:
        data = await file.read(MAX_BYTES + 1)
    finally:
        await file.close()  # the spooled upload is discarded; nothing is retained (Requirement 2.7)
    try:
        return extract_bill(data, request.app.state.model_factory("bill"))
    except BillRejected as exc:
        raise ApiError(exc.status, exc.code, exc.message) from exc
    finally:
        del data


__all__ = ["router", "require_llm", "llm_available"]
