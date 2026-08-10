"""Application settings, loaded once from environment variables.

Everything configurable lives here so no module has to read os.environ directly.
"""
from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"), env_file_encoding="utf-8", extra="ignore"
    )

    # Database
    database_url: str = "postgresql+psycopg://aisa:change_me_locally@localhost:5432/ai_shopping"

    # OpenRouter — one key serves chat, vision and embeddings
    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_app_name: str = "AI Shopping Assistant"
    openrouter_site_url: str = "http://localhost:3000"

    # Models
    chat_model: str = "moonshotai/kimi-k2.5"
    vision_model: str = "moonshotai/kimi-k2.5"
    embedding_model: str = "openai/text-embedding-3-small"
    embedding_dim: int = 1536

    # Retrieval
    top_k: int = 6
    chunk_size: int = 500
    chunk_overlap: int = 80
    max_history_messages: int = 8

    # App
    app_env: str = "development"
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:3000"
    upload_dir: str = "./data/uploads"
    max_image_px: int = 1024

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
