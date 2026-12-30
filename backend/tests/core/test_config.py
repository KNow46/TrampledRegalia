import pytest
from pydantic import ValidationError

from app.core.config import Settings


class TestSettings:
    def test_default_app_settings_are_loaded(self) -> None:
        settings = Settings(_env_file=None)

        assert settings.app_name == "Trampled Regalia Backend"
        assert settings.app_version == "0.1.0"
        assert settings.debug is False
        assert settings.database_url == "sqlite:///./app.db"
        assert settings.sql_echo is False
        assert settings.secret_key != "change-me-in-production"
        assert len(settings.secret_key) >= 32
        assert settings.access_token_expire_minutes == 30
        assert settings.email_verification_token_expire_hours == 24
        assert settings.password_reset_token_expire_minutes == 30
        assert settings.frontend_url == "http://localhost:5173"
        assert settings.email_from == "noreply@example.com"
        assert settings.smtp_host == "localhost"
        assert settings.smtp_port == 1025
        assert settings.smtp_username is None
        assert settings.smtp_password is None
        assert settings.smtp_use_tls is False
        assert settings.cors_origins == ["http://localhost:5173", "http://127.0.0.1:5173"]

    def test_rejects_example_secret_key(self) -> None:
        with pytest.raises(ValidationError):
            Settings(_env_file=None, secret_key="change-me-in-production")
