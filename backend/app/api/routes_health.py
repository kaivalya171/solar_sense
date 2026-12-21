from fastapi import APIRouter

from app.agents.model import llm_available

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.get("/status")
def status() -> dict:
    return {"api": True, "llm_available": llm_available()}
