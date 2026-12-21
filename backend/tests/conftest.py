import os

from hypothesis import settings

settings.register_profile("solarsense", max_examples=100, deadline=None)
settings.load_profile("solarsense")

os.environ.setdefault("LLM_DISABLED", "false")
