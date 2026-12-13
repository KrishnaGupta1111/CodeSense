"""App settings, loaded from the .env file at the project root.

pydantic-settings reads environment variables (and .env) into a typed object.
If a required value is missing, the app stops at startup with a clear error,
not later in the middle of a request.

Only settings used by the current step are declared here. New ones are added in the step that needs them.
"""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/config.py -> parents[2] is the project root (where .env lives)
ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        extra="ignore",  # .env holds keys for later steps; ignore the ones not declared yet
    )

    database_url: str  # required: e.g. postgresql+asyncpg://USER:PASSWORD@localhost:5435/DBNAME


settings = Settings()
