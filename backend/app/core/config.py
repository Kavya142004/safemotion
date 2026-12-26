from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All configuration comes from environment variables (or a local .env file)."""

    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    environment: Literal["development", "test", "production"] = "development"
    database_url: str
    jwt_secret: SecretStr
    static_dir: Path | None = None
    log_level: str = "INFO"

    access_token_minutes: int = 15
    refresh_token_days: int = 14
    login_rate_per_minute: int = 10
    # PROJECT SETTINGS
    watch_cameras: bool = True  # network cameras are watched by the server

    @field_validator("database_url")
    @classmethod
    def use_pymysql(cls, url: str) -> str:
        # Hosting providers hand out mysql:// addresses; SQLAlchemy needs the driver name.
        if url.startswith("mysql://"):
            return "mysql+pymysql://" + url.removeprefix("mysql://")
        return url

    @field_validator("static_dir", mode="before")
    @classmethod
    def blank_is_none(cls, value: object) -> object:
        return value or None

    @model_validator(mode="after")
    def check_secret(self) -> "Settings":
        if len(self.jwt_secret.get_secret_value()) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
