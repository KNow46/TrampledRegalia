"""Create a 100x100 world with two players and one castle each. For local development only.

Run from backend/:  uv run python -m scripts.seed_dev_world
"""

import argparse
import asyncio
import secrets
from urllib.parse import urlparse

from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import settings
from app.core.security import get_password_hash, utcnow
from app.db.session import engine
from app.models import Player, Territory, User, World
from app.repositories.users import get_user_by_email, get_user_by_username
from app.schemas.auth import normalize_email

WORLD_SIZE = 100
SECOND_EMAIL = "player2@example.com"
CASTLES = ((25, 25), (74, 74))


async def _ensure_user(session: AsyncSession, email: str, password: str, is_admin: bool) -> tuple[User, bool]:
    """Return the user and whether the given password was set on it."""
    user = await get_user_by_email(session, email)
    if user is None:
        base = email.split("@", 1)[0][:40]
        username, number = base, 1
        while await get_user_by_username(session, username) is not None:
            username, number = f"{base}-{number}", number + 1
        user = User(email=email, username=username)

    password_set = user.hashed_password is None
    if password_set:
        user.hashed_password = get_password_hash(password)
    user.is_admin = user.is_admin or is_admin
    user.is_verified = True
    user.updated_at = utcnow()
    session.add(user)
    await session.flush()
    return user, password_set


async def seed(session: AsyncSession, admin_email: str, password: str) -> None:
    admin, admin_password_set = await _ensure_user(session, normalize_email(admin_email), password, is_admin=True)
    second, second_password_set = await _ensure_user(session, SECOND_EMAIL, password, is_admin=False)

    if (await session.exec(select(Player).where(Player.user_id == admin.id))).first() is not None:
        await session.commit()
        print(f"{admin.email} already has a player, so no new world was created. Run `make clean-db` to start over.")
    else:
        world = World()
        session.add(world)
        await session.flush()

        players = [Player(user_id=user.id, world_id=world.id, nickname=user.username) for user in (admin, second)]
        session.add_all(players)
        await session.flush()

        owners = {coords: player.id for coords, player in zip(CASTLES, players, strict=True)}
        session.add_all(
            Territory(world_id=world.id, q=q, r=r, owner_id=owners.get((q, r)), has_castle=(q, r) in owners)
            for q in range(WORLD_SIZE)
            for r in range(WORLD_SIZE)
        )
        await session.commit()
        print(f"Created world {world.id}: {WORLD_SIZE}x{WORLD_SIZE}, castles at {CASTLES[0]} and {CASTLES[1]}.")

    for user, password_set in ((admin, admin_password_set), (second, second_password_set)):
        print(f"  {user.email}: {'password ' + password if password_set else 'password unchanged'}")


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--admin-email", default=settings.admin_email, help="default: BACKEND_ADMIN_EMAIL")
    parser.add_argument("--password", help="for accounts that have none yet (random if omitted)")
    args = parser.parse_args()

    if urlparse(settings.frontend_url).hostname not in {"localhost", "127.0.0.1"}:
        raise SystemExit("Refusing to seed: BACKEND_FRONTEND_URL is not localhost.")

    if not args.admin_email:
        raise SystemExit("Set BACKEND_ADMIN_EMAIL in backend/.env or pass --admin-email.")

    async with AsyncSession(engine, expire_on_commit=False) as session:
        await seed(session, args.admin_email, args.password or secrets.token_urlsafe(12))
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
