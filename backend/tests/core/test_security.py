import base64
from datetime import timedelta
import json
import time

from app.core.security import create_access_token, decode_access_token


class TestSecurity:
    def test_access_token_exp_uses_utc_epoch_when_local_timezone_is_not_utc(self, monkeypatch) -> None:
        monkeypatch.setenv("TZ", "Europe/Warsaw")
        if hasattr(time, "tzset"):
            time.tzset()

        try:
            before = int(time.time())
            token = create_access_token("123", timedelta(minutes=30))
            after = int(time.time())
            payload = json.loads(base64.urlsafe_b64decode(token.split(".")[1] + "=="))

            decoded_payload = decode_access_token(token)

            assert 30 * 60 - 2 <= payload["exp"] - before <= 30 * 60 + (after - before) + 2
            assert decoded_payload is not None
            assert decoded_payload["sub"] == "123"
        finally:
            monkeypatch.setenv("TZ", "UTC")
            if hasattr(time, "tzset"):
                time.tzset()
