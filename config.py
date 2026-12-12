import re
from collections.abc import Iterable
from functools import cache
from typing import Annotated

from pydantic import (
    AnyHttpUrl,
    BeforeValidator,
    Field,
    SecretStr,
    TypeAdapter,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

_EMAIL_FORMAT_REGEX = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")
_DEFAULT_CORS_ALLOWED_ORIGINS = (
    "http://localhost:4200",
    "http://127.0.0.1:4200",
)
_ORIGIN_URL_ADAPTER = TypeAdapter(AnyHttpUrl)


def _normalize_cors_origin(raw: object) -> str:
    if not isinstance(raw, str):
        raise ValueError("Each CORS origin must be a string.")
    origin = raw.strip()
    if origin == "*":
        raise ValueError("CORS_ALLOWED_ORIGINS cannot contain wildcard '*'.")
    url = _ORIGIN_URL_ADAPTER.validate_python(origin)
    if (
        url.username
        or url.password
        or (url.path and url.path != "/")
        or url.query
        or url.fragment
    ):
        raise ValueError(
            f"Invalid CORS origin {origin!r}; expected 'http(s)://host[:port]'."
        )
    return str(url).rstrip("/")


def parse_cors_allowed_origins(value: object) -> list[str]:
    items: Iterable[object]
    if isinstance(value, str):
        items = [part for part in value.split(",") if part.strip()]
    elif isinstance(value, (list, tuple, set)):
        items = value
    else:
        raise ValueError(
            "CORS_ALLOWED_ORIGINS must be a comma-separated string or list."
        )
    return list(dict.fromkeys(_normalize_cors_origin(item) for item in items))


CorsAllowedOrigins = Annotated[
    list[str],
    NoDecode,
    BeforeValidator(parse_cors_allowed_origins),
]


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = Field(min_length=1)


class CorsSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    cors_allowed_origins: CorsAllowedOrigins = Field(
        default_factory=lambda: list(_DEFAULT_CORS_ALLOWED_ORIGINS)
    )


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
    cors_allowed_origins: CorsAllowedOrigins = Field(
        default_factory=lambda: list(_DEFAULT_CORS_ALLOWED_ORIGINS)
    )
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
    registration_invite_code: SecretStr | None = None

    @field_validator("aws_profile", mode="before")
    @classmethod
    def _empty_str_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("registration_invite_code", mode="before")
    @classmethod
    def _normalize_registration_invite_code(cls, value: object) -> object:
        if isinstance(value, SecretStr):
            value = value.get_secret_value()
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return None
            if len(stripped) > 128:
                raise ValueError(
                    "REGISTRATION_INVITE_CODE must be at most 128 characters."
                )
            return stripped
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
def get_cors_settings() -> CorsSettings:
    return CorsSettings()


@cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg] # Loaded from .env file
