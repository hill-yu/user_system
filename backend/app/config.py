from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


DEFAULT_DATABASE_URL = f"sqlite:///{(Path(__file__).resolve().parent.parent / 'user_system.db').as_posix()}"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "adx-user-system"
    database_url: str = DEFAULT_DATABASE_URL
    secret_key: str = "change-me"
    sql_echo: bool = False
    mid_platform_base_url: str = "http://127.0.0.1:8000"
    mid_platform_operator_token: SecretStr = SecretStr("")
    nowmobi_api_base_url: str = "https://crm.nowmobi.top"
    nowmobi_api_key: SecretStr = SecretStr("")
    nowmobi_uid: str = ""
    nowmobi_source_currency: str = "USD"
    tag_ad_api_base_url: str = "https://api.tag.ad"
    tag_ad_api_key: SecretStr = SecretStr("")
    tag_ad_auto_sync_enabled: bool = False
    datamanager_magikgames_api_base_url: str = "https://datamanager.leiyanggame.com"
    datamanager_magikgames_api_key: SecretStr = SecretStr("")
    datamanager_magikgames_auto_sync_enabled: bool = False
    session_ttl_hours: int = 24
    report_gray_node_keys: str = ""
    report_daily_require_finalized: bool = True


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
