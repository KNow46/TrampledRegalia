import pytest
from httpx import AsyncClient
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.security import create_access_token
from app.models import Player, Territory, User, World


async def _user(session: AsyncSession, name: str) -> User:
    user = User(email=f"{name}@example.com", username=name, is_verified=True)
    session.add(user)
    await session.commit()
    return user


def _auth(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(str(user.id))}"}


@pytest.mark.asyncio
async def test_player_sees_own_world_and_others_do_not(client: AsyncClient, session: AsyncSession) -> None:
    member, stranger = await _user(session, "member"), await _user(session, "stranger")
    world = World()
    session.add(world)
    await session.commit()
    player = Player(user_id=member.id, world_id=world.id, nickname="member")
    session.add(player)
    await session.commit()
    territory = Territory(world_id=world.id, q=1, r=2, owner_id=player.id, has_castle=True)
    session.add(territory)
    await session.commit()

    worlds = await client.get("/worlds", headers=_auth(member))
    world_map = await client.get(f"/worlds/{world.id}/map", headers=_auth(member))

    assert worlds.json() == [{"id": world.id, "nickname": "member"}]
    assert world_map.json() == {
        "player_id": player.id,
        "players": {str(player.id): "member"},
        "territories": [
            {
                "id": territory.id,
                "q": 1,
                "r": 2,
                "owner_id": player.id,
                "has_castle": True,
                "terrain": "plain",
                "building_type": None,
                "construction": None,
            }
        ],
    }
    assert (await client.get("/worlds", headers=_auth(stranger))).json() == []
    assert (await client.get(f"/worlds/{world.id}/map", headers=_auth(stranger))).status_code == 404
    assert (await client.get("/worlds")).status_code == 401
