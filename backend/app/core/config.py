from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# <repo>/data/finki when running from a checkout. The Docker image downloads the dataset at
# build time and sets DATA_DIR=/opt/wattwise/data/finki (see backend/Dockerfile).
DEFAULT_DATA_DIR = Path(__file__).resolve().parents[3] / "data" / "finki"

# All calendar features (days, hours, weekdays) use the local time of North Macedonia.
MARKET_TIMEZONE = "Europe/Skopje"


class Settings(BaseSettings):
    """Application settings, read from environment variables (and `.env` files when present)."""

    model_config = SettingsConfigDict(
        # The repository-level .env is used when running from `backend/`; a local .env wins.
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    data_dir: Path = DEFAULT_DATA_DIR
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    # VEZILKA LiteLLM gateway (OpenAI-compatible). Without a key and a model the assistant
    # answers deterministically from the analytics results.
    litellm_base_url: str = "https://litellm.vezilka.ai/v1"
    litellm_api_key: SecretStr | None = None
    qwen_model: str | None = None
    llm_timeout_seconds: float = 45.0

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def llm_configured(self) -> bool:
        key = self.litellm_api_key.get_secret_value().strip() if self.litellm_api_key else ""
        return bool(key) and bool((self.qwen_model or "").strip()) and bool(self.litellm_base_url)


@lru_cache
def get_settings() -> Settings:
    return Settings()
