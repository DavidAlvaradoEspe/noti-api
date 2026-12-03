from functools import cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = Field(min_length=1)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    secret_key: SecretStr = Field(min_length=1)
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    database_url: str = Field(min_length=1)
    hibp_enabled: bool = True
    hibp_base_url: str = Field(
        default="https://api.pwnedpasswords.com/range",
        min_length=1,
    )
    hibp_timeout_seconds: float = Field(default=2.0, gt=0)


@cache
def get_database_settings() -> DatabaseSettings:
    return DatabaseSettings()  # type: ignore[call-arg] # Loaded from .env file


@cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg] # Loaded from .env file
