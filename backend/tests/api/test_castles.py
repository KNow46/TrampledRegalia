import pytest
from httpx import AsyncClient
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.security import create_access_token
from app.models import Building, Player, Territory, User, World


@pytest.mark.asyncio
async def test_only_owner_sees_castle_buildings(client: AsyncClient, session: AsyncSession) -> None:
    users = [User(email=f"{name}@example.com", username=name, is_verified=True) for name in ("owner", "rival")]
    world = World()
    session.add_all([*users, world])
    await session.commit()
    owner, rival = (Player(user_id=user.id, world_id=world.id, nickname=user.username) for user in users)
    session.add_all([owner, rival])
    await session.commit()
    castle = Territory(world_id=world.id, q=0, r=0, owner_id=owner.id, has_castle=True)
    session.add(castle)
    await session.commit()
    session.add(Building(territory_id=castle.id, building_type="walls", is_external=False, level=7, hp=100))
    await session.commit()

    url = f"/worlds/{world.id}/castles/{castle.id}"
    owner_headers, rival_headers = ({"Authorization": f"Bearer {create_access_token(str(user.id))}"} for user in users)

    response = await client.get(url, headers=owner_headers)

    levels = {item["building_type"]: item["level"] for item in response.json()["buildings"]}
    assert levels == {"walls": 7, "forge": 0, "barracks": 0, "well": 0}
    assert (await client.get(url, headers=rival_headers)).status_code == 404
