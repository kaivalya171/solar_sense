from fastapi import APIRouter, Request

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.get("/status")
def status(request: Request) -> dict:
    return {"api": True, "llm_available": request.app.state.llm_available()}
