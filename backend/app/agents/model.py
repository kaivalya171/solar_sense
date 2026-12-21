"""Bedrock model factory and availability probe (probe completed in task 11.1)."""

from app.config import get_settings


def llm_available() -> bool:
    return not get_settings().llm_disabled
