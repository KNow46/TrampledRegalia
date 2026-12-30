from app.models.user import EmailVerificationToken, PasswordResetToken, User


class TestUserModel:
    def test_user_defaults(self) -> None:
        user = User(email="user@example.com", username="test_user", hashed_password="hash")

        assert user.id is None
        assert user.email == "user@example.com"
        assert user.username == "test_user"
        assert user.is_active is True
        assert user.is_verified is False
        assert user.created_at is not None
        assert user.updated_at is not None

    def test_auth_table_names(self) -> None:
        assert User.__tablename__ == "users"
        assert EmailVerificationToken.__tablename__ == "email_verification_tokens"
        assert PasswordResetToken.__tablename__ == "password_reset_tokens"
