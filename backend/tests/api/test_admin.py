import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlmodel.ext.asyncio.session import AsyncSession

from app.admin import setup_admin
from app.core.security import get_password_hash
from app.models.user import User


@pytest.mark.asyncio
@pytest.mark.parametrize(("is_admin", "expected_status"), [(True, 200), (False, 302)])
async def test_only_admin_can_use_panel(
    test_engine: AsyncEngine, session: AsyncSession, is_admin: bool, expected_status: int
) -> None:
    session.add(
        User(
            email="user@example.com",
            username="user",
            hashed_password=get_password_hash("secret-password"),
            is_verified=True,
            is_admin=is_admin,
        )
    )
    await session.commit()
    app = FastAPI()
    setup_admin(app, test_engine)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        await client.post("/admin/login", data={"username": "user@example.com", "password": "secret-password"})
        response = await client.get("/admin/user/list")

    assert response.status_code == expected_status


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("email", "is_admin", "expected_status"),
    [("user@example.com", True, 200), ("user@example.com", False, 302), ("other@example.com", True, 302)],
)
async def test_google_login(
    test_engine: AsyncEngine,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
    email: str,
    is_admin: bool,
    expected_status: int,
) -> None:
    session.add(User(email="user@example.com", username="user", is_verified=True, is_admin=is_admin))
    await session.commit()
    monkeypatch.setattr(
        "app.admin.verify_google_id_token",
        lambda credential: {"sub": "google-sub", "email": email, "email_verified": True},
    )
    app = FastAPI()
    setup_admin(app, test_engine)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        await client.post("/admin/login", data={"credential": "token"})
        response = await client.get("/admin/user/list")

    assert response.status_code == expected_status
