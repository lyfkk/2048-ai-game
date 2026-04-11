from dataclasses import dataclass
from functools import lru_cache
import os
from pathlib import Path

from dotenv import load_dotenv


ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


def _get_env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def _get_optional_env(name: str) -> str | None:
    value = _get_env(name)
    return value or None


@dataclass(frozen=True, slots=True)
class Settings:
    app_name: str
    environment: str
    debug: bool
    ai_provider: str
    openai_api_key: str | None
    openai_base_url: str | None
    openai_model: str | None


@lru_cache
def get_settings() -> Settings:
    return Settings(
        app_name=_get_env("APP_NAME", "2048 AI Game"),
        environment=_get_env("APP_ENV", "development"),
        debug=_get_env("APP_DEBUG", "false").lower() == "true",
        ai_provider=_get_env("AI_PROVIDER", "heuristic").lower(),
        openai_api_key=_get_optional_env("OPENAI_API_KEY"),
        openai_base_url=_get_optional_env("OPENAI_BASE_URL"),
        openai_model=_get_optional_env("OPENAI_MODEL"),
    )


settings = get_settings()
