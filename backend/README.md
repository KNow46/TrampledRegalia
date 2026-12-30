# Backend scaffold: FastAPI + SQLModel + Alembic

This is a starter backend structure for an API built with FastAPI, SQLModel, and Alembic migrations.

## Structure

```text
backend/
├── alembic/
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
│       ├── 081a9ea95b35_add_user.py
│       └── 9c1b9f6d3a2e_add_google_auth.py
├── app/
│   ├── api/
│   │   ├── routes/
│   │   │   └── health.py
│   │   └── router.py
│   ├── core/
│   │   └── config.py
│   ├── db/
│   │   └── session.py
│   ├── models/
│   │   └── user.py
│   ├── schemas/
│   │   └── auth.py
│   ├── services/
│   │   ├── auth.py
│   │   └── email.py
│   └── main.py
├── tests/
│   ├── api/
│   │   └── test_health.py
│   ├── core/
│   │   └── test_config.py
│   ├── models/
│   │   └── test_user.py
│   ├── services/
│   │   └── test_email.py
│   └── conftest.py
├── .env.example
├── alembic.ini
├── main.py
├── pytest.ini
└── pyproject.toml
```

## Included components

- `app/main.py` — FastAPI application instance.
- `app/api/` — HTTP routers.
- `app/core/config.py` — environment-based configuration.
- `app/db/session.py` — SQLModel/SQLAlchemy engine and session.
- `app/models/` — SQLModel models.
- `alembic/` + `alembic.ini` — database migrations.
- `tests/` — top-level class-based pytest suite grouped by domain.
- `pytest.ini` — pytest discovery and naming configuration.

## Quick start

```bash
uv sync --dev
cp .env.example .env
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

## Useful commands

Format code with pre-commit:

```bash
uv run pre-commit run --all-files
```

Create a new migration after changing models:

```bash
uv run alembic revision --autogenerate -m "describe-change"
```

Apply migrations:

```bash
uv run alembic upgrade head
```

Run the app through the `main.py` entrypoint:

```bash
uv run python main.py
```

Run the test suite:

```bash
uv run pytest
```

## Starter endpoints

- `GET /`
- `GET /health`
- `GET /health/db`

## Authentication endpoints

- `POST /auth/register` — create a user account and send an email confirmation link.
- `POST /auth/confirm-email` — confirm the email address with a token from the email link.
- `POST /auth/resend-verification` — resend a confirmation email for an unverified account.
- `POST /auth/login` — log in with a confirmed email address and receive a Bearer access token.
- `GET /auth/me` — return the current authenticated and verified user.
- `POST /auth/forgot-password` — send a password reset link if the account exists.
- `POST /auth/reset-password` — set a new password with a password reset token.

Email delivery is implemented in `app/services/email.py` through SMTP. For local development, the defaults target a
debug SMTP server on `localhost:1025`; for a real environment, set the SMTP variables below to your provider settings.

Relevant environment variables:

- `BACKEND_SECRET_KEY`
- `BACKEND_ACCESS_TOKEN_EXPIRE_MINUTES`
- `BACKEND_EMAIL_VERIFICATION_TOKEN_EXPIRE_HOURS`
- `BACKEND_PASSWORD_RESET_TOKEN_EXPIRE_MINUTES`
- `BACKEND_FRONTEND_URL`
- `BACKEND_EMAIL_FROM`
- `BACKEND_SMTP_HOST`
- `BACKEND_SMTP_PORT`
- `BACKEND_SMTP_USERNAME`
- `BACKEND_SMTP_PASSWORD`
- `BACKEND_SMTP_USE_TLS`

You can test email delivery locally with Mailpit:

```bash
docker run --rm -p 1025:1025 -p 8025:8025 axllent/mailpit
```

Then open `http://localhost:8025` to inspect confirmation and password reset emails.
