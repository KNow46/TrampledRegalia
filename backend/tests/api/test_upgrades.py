from datetime import timedelta

import pytest
from httpx import AsyncClient
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.security import create_access_token, utcnow
from app.models import Building, Player, Territory, User, World


@pytest.mark.asyncio
async def test_building_is_paid_for_takes_time_and_gains_a_level(client: AsyncClient, session: AsyncSession) -> None:
    user = User(email="owner@example.com", username="owner", is_verified=True)
    world = World()
    session.add_all([user, world])
    await session.commit()
    player = Player(user_id=user.id, world_id=world.id, nickname="owner", wood=100, stone=60)
    session.add(player)
    await session.commit()
    castle = Territory(world_id=world.id, q=0, r=0, owner_id=player.id, has_castle=True)
    session.add(castle)
    await session.commit()
    headers = {"Authorization": f"Bearer {create_access_token(str(user.id))}"}
    url = f"/worlds/{world.id}/castles/{castle.id}"

    def well(response):
        return next(item for item in response.json()["buildings"] if item["building_type"] == "well")

    started = well(await client.post(f"{url}/buildings/well/upgrade", headers=headers))

    assert started["level"] == 0
    assert 0 < started["upgrade"]["remaining_seconds"] <= started["upgrade"]["duration_seconds"]
    await session.refresh(player)
    assert (player.wood, player.stone) == (70, 10)

    busy = await client.post(f"{url}/buildings/well/upgrade", headers=headers)
    assert busy.json() == {"detail": "Upgrade already in progress"}
    poor = await client.post(f"{url}/buildings/walls/upgrade", headers=headers)
    assert poor.json() == {"detail": "Not enough resources"}
    assert (await client.post(f"{url}/buildings/moat/upgrade", headers=headers)).status_code == 404

    building = (await session.exec(select(Building))).one()
    building.upgrade_finishes_at = utcnow() - timedelta(seconds=1)
    session.add(building)
    await session.commit()

    finished = well(await client.get(url, headers=headers))

    assert finished["level"] == 1
    assert finished["upgrade"]["remaining_seconds"] is None
