"""Bedrock model factory and language-model availability (Requirement 14.4)."""

from __future__ import annotations

import time
from collections.abc import Callable

from strands.models import BedrockModel
from strands.models.model import Model

from app.config import get_settings

_PROBE_TTL_S = 60.0
_probe_cache: tuple[float, bool] | None = None

# Tests and LLM-free demos replace this with a factory returning ScriptedModel instances.
ModelFactory = Callable[[str], Model]


def bedrock_model(purpose: str = "default", temperature: float = 0.2) -> Model:
    s = get_settings()
    return BedrockModel(model_id=s.bedrock_model_id, region_name=s.aws_region, temperature=temperature,
                        max_tokens=2000)


def _credentials_available() -> bool:
    try:
        import boto3

        return boto3.Session().get_credentials() is not None
    except Exception:
        return False


def llm_available() -> bool:
    """False when disabled by configuration or when no AWS credentials can be resolved (cached 60 s)."""
    global _probe_cache
    if get_settings().llm_disabled:
        return False
    now = time.monotonic()
    if _probe_cache and now - _probe_cache[0] < _PROBE_TTL_S:
        return _probe_cache[1]
    ok = _credentials_available()
    _probe_cache = (now, ok)
    return ok


def reset_probe() -> None:
    global _probe_cache
    _probe_cache = None
