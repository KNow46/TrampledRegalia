import pytest

from app.services import auth


def test_google_token_check_tolerates_clock_skew(monkeypatch: pytest.MonkeyPatch) -> None:
    received = {}

    def fake_verify(credential, request, audience, clock_skew_in_seconds=0):
        received["skew"] = clock_skew_in_seconds
        return {"iss": "accounts.google.com"}

    monkeypatch.setattr(auth.settings, "google_client_id", "client-id")
    monkeypatch.setattr(auth.id_token, "verify_oauth2_token", fake_verify)

    auth.verify_google_id_token("token")

    assert received["skew"] >= 5
