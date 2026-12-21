import os

import pytest
from fastapi.testclient import TestClient
from hypothesis import settings

settings.register_profile("solarsense", max_examples=100, deadline=None)
settings.load_profile("solarsense")

os.environ.setdefault("LLM_DISABLED", "false")


@pytest.fixture
def app():
    from app.core.data.profile_store import MemoryProfileStore
    from app.main import create_app

    return create_app(profile_store=MemoryProfileStore())


@pytest.fixture
def client(app):
    return TestClient(app)
