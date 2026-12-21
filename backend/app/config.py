"""Runtime settings read from environment variables."""

from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    # Environment variables win over backend/.env (which is git-ignored and holds local API keys).
    model_config = SettingsConfigDict(env_prefix="", case_sensitive=False, env_file=REPO_ROOT / "backend" / ".env",
                                      extra="ignore")

    data_dir: Path = REPO_ROOT / "data"
    llm_provider: Literal["bedrock", "gemini"] = "bedrock"
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model_id: str = "gemini-3.5-flash"
    # Tried in order when the primary model is overloaded (HTTP 503/429).
    gemini_fallback_model_ids: str = "gemini-3.5-flash-lite,gemini-3.1-flash-lite"
    bedrock_model_id: str = "us.anthropic.claude-sonnet-4-5-20250929-v1:0"
    aws_region: str = "us-east-1"
    database_url: str = ""  # Postgres URL (Render, Railway); takes precedence over table_name
    table_name: str = ""  # DynamoDB table (AWS); empty and no database_url -> local SQLite
    sqlite_path: Path = REPO_ROOT / "backend" / "solarsense.sqlite3"
    sessions_bucket: str = ""  # empty -> in-memory Advisor sessions
    sns_topic_arn: str = ""  # empty -> alerts stored only
    live_data: bool = False
    llm_disabled: bool = False
    demo_date: date = date(2024, 5, 20)  # dust season, before the monsoon
    events_secret: str = "dev-secret"
    cors_origins: str = "*"


@lru_cache
def get_settings() -> Settings:
    return Settings()
