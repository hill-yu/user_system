from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "adx-user-system"
    database_url: str = "sqlite:///./user_system.db"
    secret_key: str = "change-me"
    sql_echo: bool = False
    mid_platform_base_url: str = "http://127.0.0.1:8000"
    session_ttl_hours: int = 24


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
