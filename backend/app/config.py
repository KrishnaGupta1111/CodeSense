from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# .env is in the project root, two folders up from this file
ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT_DIR / ".env", extra="ignore")

    database_url: str

    github_client_id: str
    github_client_secret: str

    # used by the app itself (bot) to read code, see github.py
    github_app_id: str
    github_private_key_path: str
    # proves a webhook really comes from github. must not be empty, or anyone could sign a fake one
    github_webhook_secret: str = Field(min_length=1)

    gemini_api_key: str
    gemini_model: str
    # changing this means re-indexing, vectors from different models can't be compared
    gemini_embedding_model: str

    backend_url: str = "http://localhost:8000"
    frontend_url: str = "http://localhost:3000"

    # only send cookies over https (turn this on in production)
    cookie_secure: bool = False


settings = Settings()
