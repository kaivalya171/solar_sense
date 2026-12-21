"""Language-model factory and availability (Requirement 14.4).

LLM_PROVIDER selects the provider: "bedrock" (default; Claude on Amazon Bedrock via the Lambda role
or local AWS credentials) or "gemini" (Google Gemini with GEMINI_API_KEY). Everything above this
module (agents, tools, Number_Guard, evals) is provider-independent.
"""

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


def gemini_model(purpose: str = "default", temperature: float = 0.2) -> Model:
    """Primary Gemini model with fallbacks: Strands' FallbackStrategy moves to the next model when one fails."""
    from strands.models import FallbackStrategy, ModelRouter, RoutingCandidate
    from strands.models.gemini import GeminiModel

    s = get_settings()
    ids = [s.gemini_model_id, *[m.strip() for m in s.gemini_fallback_model_ids.split(",") if m.strip()]]
    models = [GeminiModel(client_args={"api_key": s.gemini_api_key.get_secret_value()}, model_id=mid,
                          params={"temperature": temperature, "max_output_tokens": 4000}) for mid in ids]
    if len(models) == 1:
        return models[0]
    return ModelRouter([RoutingCandidate(m, name=mid) for m, mid in zip(models, ids, strict=True)],
                       strategy=FallbackStrategy())


def make_model(purpose: str = "default", temperature: float = 0.2) -> Model:
    if get_settings().llm_provider == "gemini":
        return gemini_model(purpose, temperature)
    return bedrock_model(purpose, temperature)


def _credentials_available() -> bool:
    s = get_settings()
    if s.llm_provider == "gemini":
        return bool(s.gemini_api_key.get_secret_value())
    try:
        import boto3

        return boto3.Session().get_credentials() is not None
    except Exception:
        return False


def llm_available() -> bool:
    """False when disabled by configuration or when the provider has no credentials (cached 60 s)."""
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
