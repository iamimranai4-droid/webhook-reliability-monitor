from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: SecretStr
    webhook_secret_store: SecretStr = Field(min_length=32)
    signature_tolerance_seconds: int = Field(default=300, gt=0)
    admin_api_key: SecretStr = Field(min_length=16)

@lru_cache
def get_settings() -> Settings:
    return Settings()