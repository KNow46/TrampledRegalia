import re

import pytest
from httpx import AsyncClient


pytestmark = pytest.mark.asyncio


def _extract_token(email_body: str) -> str:
    match = re.search(r"token=([^\s]+)", email_body)
    assert match is not None
    return match.group(1)


class TestAuthRoutes:
    @pytest.mark.parametrize("origin", ["http://localhost:5173", "http://127.0.0.1:5173"])
    async def test_register_allows_cors_preflight(self, client: AsyncClient, origin: str) -> None:
        response = await client.options(
            "/auth/register",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )

        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == origin

    async def test_register_confirm_login_and_read_current_user(self, client: AsyncClient, monkeypatch) -> None:
        sent_emails: list[dict[str, str]] = []

        async def capture_email(to_email: str, subject: str, body: str) -> None:
            sent_emails.append({"to_email": to_email, "subject": subject, "body": body})

        monkeypatch.setattr("app.services.email.send_email", capture_email)

        register_response = await client.post(
            "/auth/register",
            json={"email": "USER@example.com", "password": "secret-password", "username": "test_user"},
        )

        assert register_response.status_code == 201
        registered_user = register_response.json()
        assert registered_user["email"] == "user@example.com"
        assert registered_user["username"] == "test_user"
        assert registered_user["is_verified"] is False
        assert "hashed_password" not in registered_user
        assert sent_emails[0]["to_email"] == "user@example.com"

        login_before_confirmation = await client.post(
            "/auth/login",
            json={"email": "user@example.com", "password": "secret-password"},
        )
        assert login_before_confirmation.status_code == 403

        confirmation_token = _extract_token(sent_emails[0]["body"])
        confirmation_response = await client.post("/auth/confirm-email", json={"token": confirmation_token})
        assert confirmation_response.status_code == 200
        assert confirmation_response.json() == {"detail": "Email address confirmed"}

        login_response = await client.post(
            "/auth/login",
            json={"email": "user@example.com", "password": "secret-password"},
        )
        assert login_response.status_code == 200
        token_payload = login_response.json()
        assert token_payload["token_type"] == "bearer"
        assert token_payload["access_token"]
        assert token_payload["user"]["is_verified"] is True

        me_response = await client.get("/auth/me", headers={"Authorization": f"Bearer {token_payload['access_token']}"})
        assert me_response.status_code == 200
        assert me_response.json()["email"] == "user@example.com"
        assert me_response.json()["username"] == "test_user"

    async def test_google_auth_creates_and_logs_in_verified_user(self, client: AsyncClient, monkeypatch) -> None:
        def fake_verify_google_id_token(credential: str) -> dict[str, object]:
            assert credential == "valid-google-token"
            return {
                "iss": "https://accounts.google.com",
                "sub": "google-user-123",
                "email": "Google.User@example.com",
                "email_verified": True,
            }

        monkeypatch.setattr("app.services.auth.verify_google_id_token", fake_verify_google_id_token)

        response = await client.post("/auth/google", json={"credential": "valid-google-token"})

        assert response.status_code == 200
        token_payload = response.json()
        assert token_payload["token_type"] == "bearer"
        assert token_payload["access_token"]
        assert token_payload["user"]["email"] == "google.user@example.com"
        assert token_payload["user"]["username"] == "google.user"
        assert token_payload["user"]["is_verified"] is True

        me_response = await client.get("/auth/me", headers={"Authorization": f"Bearer {token_payload['access_token']}"})
        assert me_response.status_code == 200
        assert me_response.json()["email"] == "google.user@example.com"

        password_login_response = await client.post(
            "/auth/login",
            json={"email": "google.user@example.com", "password": "anything"},
        )
        assert password_login_response.status_code == 401

        second_response = await client.post("/auth/google", json={"credential": "valid-google-token"})
        assert second_response.status_code == 200
        assert second_response.json()["user"]["id"] == token_payload["user"]["id"]

    async def test_google_auth_links_existing_email_and_marks_verified(self, client: AsyncClient, monkeypatch) -> None:
        async def noop_email(to_email: str, subject: str, body: str) -> None:
            return None

        def fake_verify_google_id_token(credential: str) -> dict[str, object]:
            assert credential == "valid-google-token"
            return {
                "iss": "accounts.google.com",
                "sub": "google-user-456",
                "email": "existing@example.com",
                "email_verified": "true",
            }

        monkeypatch.setattr("app.services.email.send_email", noop_email)
        monkeypatch.setattr("app.services.auth.verify_google_id_token", fake_verify_google_id_token)

        register_response = await client.post(
            "/auth/register",
            json={"email": "existing@example.com", "password": "secret-password", "username": "existing"},
        )
        assert register_response.status_code == 201
        assert register_response.json()["is_verified"] is False

        google_response = await client.post("/auth/google", json={"credential": "valid-google-token"})

        assert google_response.status_code == 200
        google_payload = google_response.json()
        assert google_payload["user"]["id"] == register_response.json()["id"]
        assert google_payload["user"]["email"] == "existing@example.com"
        assert google_payload["user"]["username"] == "existing"
        assert google_payload["user"]["is_verified"] is True

    async def test_duplicate_registration_returns_conflict(self, client: AsyncClient, monkeypatch) -> None:
        async def noop_email(to_email: str, subject: str, body: str) -> None:
            return None

        monkeypatch.setattr("app.services.email.send_email", noop_email)
        payload = {"email": "duplicate@example.com", "username": "duplicate", "password": "secret-password"}

        assert (await client.post("/auth/register", json=payload)).status_code == 201
        duplicate_response = await client.post("/auth/register", json=payload)

        assert duplicate_response.status_code == 409

        duplicate_username_response = await client.post(
            "/auth/register",
            json={"email": "another@example.com", "username": "duplicate", "password": "secret-password"},
        )
        assert duplicate_username_response.status_code == 409

    async def test_password_reset_allows_login_with_new_password(self, client: AsyncClient, monkeypatch) -> None:
        sent_emails: list[dict[str, str]] = []

        async def capture_email(to_email: str, subject: str, body: str) -> None:
            sent_emails.append({"to_email": to_email, "subject": subject, "body": body})

        monkeypatch.setattr("app.services.email.send_email", capture_email)

        await client.post(
            "/auth/register",
            json={"email": "reset@example.com", "username": "reset_user", "password": "old-password"},
        )
        confirmation_token = _extract_token(sent_emails[0]["body"])
        await client.post("/auth/confirm-email", json={"token": confirmation_token})

        forgot_response = await client.post("/auth/forgot-password", json={"email": "reset@example.com"})

        assert forgot_response.status_code == 200
        reset_token = _extract_token(sent_emails[1]["body"])

        reset_response = await client.post(
            "/auth/reset-password",
            json={"token": reset_token, "new_password": "new-password"},
        )
        assert reset_response.status_code == 200

        old_password_login = await client.post(
            "/auth/login",
            json={"email": "reset@example.com", "password": "old-password"},
        )
        assert old_password_login.status_code == 401

        new_password_login = await client.post(
            "/auth/login",
            json={"email": "reset@example.com", "password": "new-password"},
        )
        assert new_password_login.status_code == 200

        reused_token_response = await client.post(
            "/auth/reset-password",
            json={"token": reset_token, "new_password": "another-password"},
        )
        assert reused_token_response.status_code == 400

    async def test_forgot_password_does_not_reveal_unknown_email(self, client: AsyncClient, monkeypatch) -> None:
        sent_emails: list[dict[str, str]] = []

        async def capture_email(to_email: str, subject: str, body: str) -> None:
            sent_emails.append({"to_email": to_email, "subject": subject, "body": body})

        monkeypatch.setattr(
            "app.services.email.send_email",
            capture_email,
        )

        response = await client.post("/auth/forgot-password", json={"email": "missing@example.com"})

        assert response.status_code == 200
        assert sent_emails == []

    async def test_language_is_saved_used_in_emails_and_can_be_changed(self, client: AsyncClient, monkeypatch) -> None:
        sent_emails: list[dict[str, str]] = []

        async def capture_email(to_email: str, subject: str, body: str) -> None:
            sent_emails.append({"subject": subject, "body": body})

        monkeypatch.setattr("app.services.email.send_email", capture_email)
        credentials = {"email": "pl@example.com", "password": "secret-password"}

        registered = await client.post("/auth/register", json={**credentials, "username": "polish", "language": "pl"})
        assert registered.json()["language"] == "pl"
        assert sent_emails[0]["subject"] == "Potwierdź swój adres e-mail"

        await client.post("/auth/confirm-email", json={"token": _extract_token(sent_emails[0]["body"])})
        token = (await client.post("/auth/login", json=credentials)).json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        changed = await client.patch("/auth/me", json={"language": "en"}, headers=headers)
        assert changed.json()["language"] == "en"
        assert (await client.get("/auth/me", headers=headers)).json()["language"] == "en"
        assert (await client.patch("/auth/me", json={"language": "xx"}, headers=headers)).status_code == 422
