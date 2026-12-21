import os

import pytest
from fastapi.testclient import TestClient
from hypothesis import settings

settings.register_profile("solarsense", max_examples=100, deadline=None)
settings.load_profile("solarsense")

os.environ.setdefault("LLM_DISABLED", "false")
# Unit tests never call a real model; integration runs pick the provider explicitly,
# e.g. LLM_PROVIDER=gemini uv run pytest -m integration
os.environ.setdefault("LLM_PROVIDER", "bedrock")


@pytest.fixture
def app():
    from app.core.data.profile_store import MemoryProfileStore
    from app.core.plans.store_sqlite import SqlitePlanStore
    from app.main import create_app

    return create_app(profile_store=MemoryProfileStore(), plan_store=SqlitePlanStore())


@pytest.fixture
def client(app):
    return TestClient(app)
