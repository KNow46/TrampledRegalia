from datetime import timedelta

import pytest
from httpx import AsyncClient
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.security import create_access_token, utcnow
from app.models import Army, Building, Player, RecruitmentOrder, Territory, User, World


async def _castle(session: AsyncSession, **player_fields) -> tuple[Player, Territory, dict[str, str]]:
    user = User(email="owner@example.com", username="owner", is_verified=True)
    world = World()
    session.add_all([user, world])
    await session.commit()
    player = Player(user_id=user.id, world_id=world.id, nickname="owner", **player_fields)
    session.add(player)
    await session.commit()
    castle = Territory(world_id=world.id, q=0, r=0, owner_id=player.id, has_castle=True)
    session.add(castle)
    await session.commit()
    return player, castle, {"Authorization": f"Bearer {create_access_token(str(user.id))}"}


@pytest.mark.asyncio
async def test_army_eats_food_and_then_goes_hungry(client: AsyncClient, session: AsyncSession) -> None:
    player, castle, headers = await _castle(session, food=80, resources_updated_at=utcnow() - timedelta(hours=3))
    session.add(Army(owner_id=player.id, territory_id=castle.id, units={"knight": 10}))  # 80 food an hour
    await session.commit()
    url = f"/worlds/{player.world_id}/resources"

    state = (await client.get(url, headers=headers)).json()

    # Fed for the first hour, hungry for two.
    assert state["food"] == {"amount": 0, "per_hour": -80}
    assert state["hunger"] == 20

    await session.refresh(player)
    player.resources_updated_at = utcnow() - timedelta(hours=20)
    session.add(player)
    await session.commit()
    assert (await client.get(url, headers=headers)).json()["hunger"] == 70

    await session.refresh(player)
    player.food, player.resources_updated_at = 1000, utcnow() - timedelta(hours=2)
    session.add(player)
    await session.commit()
    state = (await client.get(url, headers=headers)).json()
    assert (state["food"]["amount"], state["hunger"]) == (839, 10)


@pytest.mark.asyncio
async def test_unit_eats_from_the_moment_it_is_trained(client: AsyncClient, session: AsyncSession) -> None:
    start = utcnow() - timedelta(hours=2)
    player, castle, headers = await _castle(session, food=100, resources_updated_at=start)
    barracks = Building(territory_id=castle.id, building_type="barracks", is_external=False, level=1, hp=100)
    session.add(barracks)
    await session.commit()
    session.add(
        RecruitmentOrder(
            barracks_id=barracks.id,
            position=0,
            unit_type="knight",
            remaining=1,
            seconds_per_unit=3600,
            next_unit_at=start + timedelta(hours=1),
        )
    )
    await session.commit()

    state = (await client.get(f"/worlds/{player.world_id}/resources", headers=headers)).json()

    assert state["food"]["amount"] in (91, 92)  # one knight for the second hour only
