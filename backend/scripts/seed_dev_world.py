"""Create a 30x30 world with four players, each with a castle and the six fields around it. For local development only.

To the admin, the second player is an enemy, "ally" is an ally and "neutral" is neutral.
The admin and the enemy each have an army in the field, facing each other.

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
from app.game.relations import Stance
from app.game.territories import Terrain
from app.models import Army, Building, Player, PlayerRelation, Territory, User, World
from app.repositories.users import get_user_by_email, get_user_by_username
from app.schemas.auth import normalize_email

WORLD_SIZE = 30
# (column, row): admin, second player, ally, neutral; close to the admin, so that they are easy to reach
CASTLES = ((13, 15), (17, 15), (13, 11), (13, 19))
# Axial offsets from the castles of the admin and the enemy; outside them, as only there armies fight.
ARMY_NEXT_TO_CASTLE = ((1, 0), (-1, 0))
ARMY_UNITS = {"swordsman": 5, "spearman": 5, "archer": 5, "knight": 3, "ballista": 1, "catapult": 1}
OTHER_EMAILS = ("ally@example.com", "neutral@example.com")
CASTLE_BUILDINGS = {"walls": 7, "forge": 7, "barracks": 7, "well": 7}  # type: level
BUILDING_HP = 100  # placeholder until there is a game config
FIELDS_NEXT_TO_CASTLE = ((-1, 0), (1, 0), (0, -1), (1, -1), (-1, 1), (0, 1))  # axial (q, r) offsets
GOLD_NEXT_TO_CASTLE = (1, 0)  # east
GOLD_ELSEWHERE = ((3, 12), (12, 4), (15, 15), (18, 26), (26, 17))  # (column, row), nobody's
STARTING_RESOURCES = {"wood": 5000, "stone": 5000, "food": 5000, "iron": 5000}  # enough to try building


def _to_axial(column: int, row: int) -> tuple[int, int]:
    """Shift every second row back, so the map is a rectangle and not a rhombus."""
    return column - row // 2, row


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


async def seed(session: AsyncSession, admin_email: str, second_email: str, password: str) -> None:
    admin, admin_password_set = await _ensure_user(session, normalize_email(admin_email), password, is_admin=True)
    second, second_password_set = await _ensure_user(session, normalize_email(second_email), password, is_admin=False)

    others = [await _ensure_user(session, email, password, is_admin=False) for email in OTHER_EMAILS]
    accounts = [(admin, admin_password_set), (second, second_password_set), *others]

    if (await session.exec(select(Player).where(Player.user_id == admin.id))).first() is not None:
        await session.commit()
        print(f"{admin.email} already has a player, so no new world was created. Run `make clean-db` to start over.")
    else:
        world = World()
        session.add(world)
        await session.flush()

        players = [
            Player(user_id=user.id, world_id=world.id, nickname=user.username, **STARTING_RESOURCES)
            for user, _ in accounts
        ]
        session.add_all(players)
        await session.flush()

        castles, owners = set(), {}
        gold = {_to_axial(*position) for position in GOLD_ELSEWHERE}
        for position, player in zip(CASTLES, players, strict=True):
            q, r = _to_axial(*position)
            castles.add((q, r))
            owners[q, r] = player.id
            gold.add((q + GOLD_NEXT_TO_CASTLE[0], r + GOLD_NEXT_TO_CASTLE[1]))
            for dq, dr in FIELDS_NEXT_TO_CASTLE:
                owners[q + dq, r + dr] = player.id
        territories = [
            Territory(
                world_id=world.id,
                q=q,
                r=r,
                owner_id=owners.get((q, r)),
                has_castle=(q, r) in castles,
                terrain=Terrain.GOLD if (q, r) in gold else Terrain.PLAIN,
            )
            for row in range(WORLD_SIZE)
            for q, r in (_to_axial(column, row) for column in range(WORLD_SIZE))
        ]
        session.add_all(territories)
        await session.flush()
        session.add_all(
            Building(
                territory_id=territory.id, building_type=building_type, is_external=False, level=level, hp=BUILDING_HP
            )
            for territory in territories
            if territory.has_castle
            for building_type, level in CASTLE_BUILDINGS.items()
        )
        hexes = {(territory.q, territory.r): territory.id for territory in territories}
        for position, (dq, dr), player in zip(CASTLES, ARMY_NEXT_TO_CASTLE, players):
            q, r = _to_axial(*position)
            session.add(Army(owner_id=player.id, territory_id=hexes[q + dq, r + dr], units=dict(ARMY_UNITS)))
        me, enemy, ally, _ = players
        session.add_all(
            PlayerRelation(player_id=player.id, target_id=target.id, stance=stance)
            for player, target, stance in (
                (me, enemy, Stance.ENEMY),
                (me, ally, Stance.ALLY),
                (ally, me, Stance.ALLY),  # an alliance needs both
            )
        )
        await session.commit()
        castle_list = ", ".join(f"{player.nickname} at {castle}" for player, castle in zip(players, CASTLES))
        print(f"Created world {world.id}: {WORLD_SIZE}x{WORLD_SIZE}, castles: {castle_list}.")

    for user, password_set in accounts:
        print(f"  {user.email}: {'password ' + password if password_set else 'password unchanged'}")


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--admin-email", default=settings.admin_email, help="default: BACKEND_ADMIN_EMAIL")
    parser.add_argument(
        "--second-email", default=settings.second_player_email, help="default: BACKEND_SECOND_PLAYER_EMAIL"
    )
    parser.add_argument("--password", help="for accounts that have none yet (random if omitted)")
    args = parser.parse_args()

    if urlparse(settings.frontend_url).hostname not in {"localhost", "127.0.0.1"}:
        raise SystemExit("Refusing to seed: BACKEND_FRONTEND_URL is not localhost.")

    if not args.admin_email:
        raise SystemExit("Set BACKEND_ADMIN_EMAIL in backend/.env or pass --admin-email.")

    emails = [normalize_email(args.admin_email), normalize_email(args.second_email), *OTHER_EMAILS]
    if len(set(emails)) != len(emails):
        raise SystemExit("The players need different e-mail addresses.")

    async with AsyncSession(engine, expire_on_commit=False) as session:
        await seed(session, args.admin_email, args.second_email, args.password or secrets.token_urlsafe(12))
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
