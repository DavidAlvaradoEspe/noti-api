import re
from functools import cache

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_EMAIL_FORMAT_REGEX = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")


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
    aws_region: str = Field(default="us-east-1", min_length=1)
    aws_profile: str | None = None
    ses_from_email: str = Field(min_length=1)
    ses_timeout_seconds: float = Field(default=5.0, gt=0)
    email_daily_limit_per_user: int = Field(default=10, ge=1)
    email_daily_global_limit: int = Field(default=100, ge=1)

    @field_validator("aws_profile", mode="before")
    @classmethod
    def _empty_str_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("ses_from_email")
    @classmethod
    def _validate_ses_from_email(cls, value: str) -> str:
        normalized = value.strip()
        if not _EMAIL_FORMAT_REGEX.fullmatch(normalized):
            raise ValueError("SES_FROM_EMAIL must be a valid email address.")
        return normalized

    @model_validator(mode="after")
    def _validate_email_quotas(self) -> Settings:
        if self.email_daily_global_limit < self.email_daily_limit_per_user:
            raise ValueError(
                "EMAIL_DAILY_GLOBAL_LIMIT must be greater than or equal to "
                "EMAIL_DAILY_LIMIT_PER_USER."
            )
        return self


@cache
def get_database_settings() -> DatabaseSettings:
    return DatabaseSettings()  # type: ignore[call-arg] # Loaded from .env file


@cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg] # Loaded from .env file
