import re
from functools import cache
from typing import Literal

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
    email_provider: Literal["simulated", "ses"] = "simulated"
    aws_region: str = Field(default="us-east-1", min_length=1)
    aws_profile: str | None = None
    ses_from_email: str | None = None
    ses_timeout_seconds: float = Field(default=5.0, gt=0)

    @field_validator("aws_profile", "ses_from_email", mode="before")
    @classmethod
    def _empty_str_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @model_validator(mode="after")
    def _validate_ses_settings(self) -> Settings:
        if self.email_provider == "ses" and (
            self.ses_from_email is None
            or not _EMAIL_FORMAT_REGEX.fullmatch(self.ses_from_email)
        ):
            raise ValueError(
                "SES_FROM_EMAIL must be a valid email address when "
                "EMAIL_PROVIDER='ses'."
            )
        return self


@cache
def get_database_settings() -> DatabaseSettings:
    return DatabaseSettings()  # type: ignore[call-arg] # Loaded from .env file


@cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg] # Loaded from .env file
