"""Runtime settings read from environment variables."""

from datetime import date
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="", case_sensitive=False)

    data_dir: Path = REPO_ROOT / "data"
    bedrock_model_id: str = "us.anthropic.claude-sonnet-4-5-20250929-v1:0"
    aws_region: str = "us-east-1"
    table_name: str = ""  # empty -> local SQLite store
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
