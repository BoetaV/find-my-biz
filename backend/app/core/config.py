from functools import lru_cache
from pathlib import Path
from typing import Self

from pydantic import Field, SecretStr, model_validator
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
    site_url: str = "http://localhost:3100"
    session_days: int = 14
    booking_attempts_per_ip: int = 20
    booking_attempts_per_phone: int = 5
    clicks_per_ip: int = 300
    # Email goes to an SMTP server, or to files in email_outbox_dir while developing.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: SecretStr = SecretStr("")
    email_from: str = "Khangela <bookings@khangela.example>"
    email_outbox_dir: Path = Path("outbox")
    # Without a merchant ID, owners can pay by bank transfer only.
    payfast_merchant_id: str = ""
    payfast_merchant_key: SecretStr = SecretStr("")
    payfast_passphrase: SecretStr = SecretStr("")
    # The sandbox is PayFast's test system: no real money moves.
    payfast_sandbox: bool = True
    # Who the invoice is from, and where a bank transfer goes.
    seller_name: str = "Khangela"
    seller_details: str = ""
    bank_details: str = ""
    # Automatic WhatsApp messages about bookings. Without a number ID there are none.
    whatsapp_number_id: str = ""
    whatsapp_token: SecretStr = SecretStr("")
    whatsapp_app_secret: SecretStr = SecretStr("")
    whatsapp_verify_token: SecretStr = SecretStr("")
    whatsapp_language: str = "en"
    whatsapp_api_url: str = "https://graph.facebook.com/v27.0"
    # Meta charges for each message, so we stop here until the next month.
    whatsapp_monthly_limit: int = Field(default=500, ge=0)
    login_attempts_per_account: int = 5
    login_attempts_per_ip: int = 30
    register_attempts_per_ip: int = 10
    reset_emails_per_account: int = 3
    rate_window_minutes: int = 15

    @model_validator(mode="after")
    def payments_are_safe(self) -> Self:
        if not self.payfast_merchant_id:
            return self
        if self.is_production and self.payfast_sandbox:
            raise ValueError("Set PAYFAST_SANDBOX=false: test payments would settle real invoices")
        if not self.payfast_merchant_key.get_secret_value():
            raise ValueError("Set PAYFAST_MERCHANT_KEY")
        if not self.payfast_passphrase.get_secret_value():
            raise ValueError("Set PAYFAST_PASSPHRASE, in PayFast's settings too")
        return self

    @model_validator(mode="after")
    def whatsapp_is_complete(self) -> Self:
        secrets = (self.whatsapp_token, self.whatsapp_app_secret, self.whatsapp_verify_token)
        if self.whatsapp_number_id and not all(s.get_secret_value() for s in secrets):
            # Without them we would not hear that somebody wants us to stop.
            raise ValueError(
                "Set WHATSAPP_TOKEN, WHATSAPP_APP_SECRET and WHATSAPP_VERIFY_TOKEN too"
            )
        return self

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
