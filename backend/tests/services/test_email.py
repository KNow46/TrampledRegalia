from email.message import EmailMessage
from typing import Self

import pytest

from app.core.config import settings
from app.services.email import send_email


pytestmark = pytest.mark.asyncio


class FakeSMTP:
    instances: list[Self] = []

    def __init__(self, host: str, port: int, timeout: int) -> None:
        self.host = host
        self.port = port
        self.timeout = timeout
        self.started_tls = False
        self.login_credentials: tuple[str, str] | None = None
        self.sent_messages: list[EmailMessage] = []
        FakeSMTP.instances.append(self)

    def __enter__(self) -> Self:
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        return None

    def starttls(self) -> None:
        self.started_tls = True

    def login(self, username: str, password: str) -> None:
        self.login_credentials = (username, password)

    def send_message(self, message: EmailMessage) -> None:
        self.sent_messages.append(message)


class TestEmailService:
    async def test_send_email_uses_configured_smtp_server(self, monkeypatch) -> None:
        FakeSMTP.instances.clear()
        monkeypatch.setattr("app.services.email.smtplib.SMTP", FakeSMTP)
        monkeypatch.setattr(settings, "email_from", "sender@example.com")
        monkeypatch.setattr(settings, "smtp_host", "smtp.example.com")
        monkeypatch.setattr(settings, "smtp_port", 587)
        monkeypatch.setattr(settings, "smtp_username", "smtp-user")
        monkeypatch.setattr(settings, "smtp_password", "smtp-password")
        monkeypatch.setattr(settings, "smtp_use_tls", True)

        await send_email("user@example.com", "Confirm your email address", "Open the confirmation link")

        smtp = FakeSMTP.instances[0]
        assert smtp.host == "smtp.example.com"
        assert smtp.port == 587
        assert smtp.timeout == 10
        assert smtp.started_tls is True
        assert smtp.login_credentials == ("smtp-user", "smtp-password")
        assert len(smtp.sent_messages) == 1
        message = smtp.sent_messages[0]
        assert message["From"] == "sender@example.com"
        assert message["To"] == "user@example.com"
        assert message["Subject"] == "Confirm your email address"
        assert message.get_content() == "Open the confirmation link\n"
