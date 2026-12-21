from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    database_url: SecretStr
    environment: str = "development"
    # Origins allowed to send state-changing requests (CSRF check).
    allowed_origins: list[str] = Field(default=["http://localhost:3100"])
    media_dir: Path = Path("media")
    max_photos: int = 10
    max_photo_bytes: int = 8 * 1024 * 1024
    session_days: int = 14
    login_attempts_per_account: int = 5
    login_attempts_per_ip: int = 30
    register_attempts_per_ip: int = 10
    rate_window_minutes: int = 15

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def cookie_name(self) -> str:
        # The __Host- prefix makes browsers insist on Secure, Path=/ and no Domain.
        return "__Host-session" if self.is_production else "session"


@lru_cache
def get_settings() -> Settings:
    return Settings()
