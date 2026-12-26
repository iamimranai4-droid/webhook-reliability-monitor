from functools import lru_cache
from typing import Annotated

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

Secret = Annotated[SecretStr, Field(min_length=32)]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: SecretStr
    webhook_secret_store: Secret
    extra_source_secrets: dict[str, Secret] = {}
    signature_tolerance_seconds: int = Field(default=300, gt=0)
    admin_api_key: SecretStr = Field(min_length=16)

    def secret_for(self, source: str) -> SecretStr | None:
        """The store secret belongs to "shop". Unlisted sources get nothing."""
        if source == "shop":
            return self.webhook_secret_store
        return self.extra_source_secrets.get(source)


@lru_cache
def get_settings() -> Settings:
    return Settings()