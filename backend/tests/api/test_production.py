from datetime import timedelta

import pytest
from httpx import AsyncClient
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.security import create_access_token, utcnow
from app.models import Building, Player, Territory, User, World


@pytest.mark.asyncio
async def test_production_is_added_once_and_grows_when_the_upgrade_ends(
    client: AsyncClient, session: AsyncSession
) -> None:
    user = User(email="owner@example.com", username="owner", is_verified=True)
    world = World()
    session.add_all([user, world])
    await session.commit()
    now = utcnow()
    player = Player(
        user_id=user.id, world_id=world.id, nickname="owner", wood=0, resources_updated_at=now - timedelta(hours=2)
    )
    session.add(player)
    await session.commit()
    own = Territory(world_id=world.id, q=0, r=0, owner_id=player.id)
    nobodys = Territory(world_id=world.id, q=1, r=0)
    session.add_all([own, nobodys])
    await session.commit()
    session.add_all(
        [
            Building(
                territory_id=own.id,
                building_type="sawmill",
                is_external=True,
                level=1,
                hp=100,
                upgrade_finishes_at=now - timedelta(hours=1),
            ),
            Building(territory_id=nobodys.id, building_type="sawmill", is_external=True, level=5, hp=100),
        ]
    )
    await session.commit()
    headers = {"Authorization": f"Bearer {create_access_token(str(user.id))}"}
    url = f"/worlds/{world.id}/resources"

    first = (await client.get(url, headers=headers)).json()["wood"]
    second = (await client.get(url, headers=headers)).json()["wood"]

    # An hour at level 1 (120) and an hour at level 2 (144).
    assert first == second == {"amount": 264, "per_hour": 144}
