from functools import lru_cache
import secrets
from urllib.parse import urlparse

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="BACKEND_",
        extra="ignore",
    )

    app_name: str = "Trampled Regalia Backend"
    app_version: str = "0.1.0"
    debug: bool = False
    database_url: str = "sqlite:///./app.db"
    sql_echo: bool = False
    secret_key: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    access_token_expire_minutes: int = 30
    email_verification_token_expire_hours: int = 24
    password_reset_token_expire_minutes: int = 30
    frontend_url: str = "http://localhost:5173"
    email_from: str = "noreply@example.com"
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_use_tls: bool = False
    google_client_id: str | None = None
    admin_email: str | None = None  # the admin account created by scripts/seed_dev_world.py
    second_player_email: str = "player2@example.com"  # the other account it creates

    @field_validator("secret_key")
    @classmethod
    def validate_secret_key(cls, value: str) -> str:
        if value == "change-me-in-production" or len(value) < 32:
            raise ValueError("BACKEND_SECRET_KEY must be at least 32 characters and not use the example value")
        return value

    @property
    def cors_origins(self) -> list[str]:
        frontend_url = self.frontend_url.rstrip("/")
        origins = [frontend_url]
        parsed_frontend_url = urlparse(frontend_url)

        if parsed_frontend_url.hostname in {"localhost", "127.0.0.1"}:
            alternative_host = "127.0.0.1" if parsed_frontend_url.hostname == "localhost" else "localhost"
            alternative_netloc = alternative_host
            if parsed_frontend_url.port is not None:
                alternative_netloc = f"{alternative_host}:{parsed_frontend_url.port}"

            alternative_origin = parsed_frontend_url._replace(netloc=alternative_netloc).geturl().rstrip("/")
            if alternative_origin not in origins:
                origins.append(alternative_origin)

        return origins


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
