from datetime import timedelta

import pytest
from httpx import AsyncClient
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.security import create_access_token, utcnow
from app.models import Building, Player, RecruitmentOrder, Territory, User, World


@pytest.mark.asyncio
async def test_units_are_paid_for_and_trained_one_after_another(client: AsyncClient, session: AsyncSession) -> None:
    user = User(email="owner@example.com", username="owner", is_verified=True)
    world = World()
    session.add_all([user, world])
    await session.commit()
    player = Player(user_id=user.id, world_id=world.id, nickname="owner", food=200, wood=110, iron=0)
    session.add(player)
    await session.commit()
    castle = Territory(world_id=world.id, q=0, r=0, owner_id=player.id, has_castle=True)
    session.add(castle)
    await session.commit()
    headers = {"Authorization": f"Bearer {create_access_token(str(user.id))}"}
    url = f"/worlds/{world.id}/castles/{castle.id}/army"
    castle_id = castle.id

    async def recruit(unit_type, amount):
        return await client.post(f"{url}/recruit", json={"unit_type": unit_type, "amount": amount}, headers=headers)

    assert (await recruit("spearman", 1)).json() == {"detail": "Build the barracks first"}
    session.add(Building(territory_id=castle_id, building_type="barracks", is_external=False, level=1, hp=100))
    await session.commit()
    assert (await recruit("knight", 1)).json() == {"detail": "Not enough resources"}
    assert (await recruit("dragon", 1)).status_code == 404
    assert (await recruit("spearman", 0)).status_code == 422

    await recruit("spearman", 2)
    ordered = (await recruit("archer", 1)).json()
    await session.refresh(player)
    assert (player.food, player.wood) == (200, 0)  # units cost no food
    assert ordered["units"] == {}
    assert [order["next_unit_in"] for order in ordered["queue"]] == [15, None]

    # 40 seconds later: both spearmen (15 s each) are ready, the archer (18 s) is not.
    first = (await session.exec(select(RecruitmentOrder).order_by(RecruitmentOrder.position))).first()
    first.next_unit_at = utcnow() - timedelta(seconds=25)
    session.add(first)
    await session.commit()

    state = (await client.get(url, headers=headers)).json()

    assert state["units"] == {"spearman": 2}
    assert [(order["unit_type"], order["remaining"]) for order in state["queue"]] == [("archer", 1)]
    # Started when the second spearman was ready, 10 s ago.
    assert 6 <= state["queue"][0]["next_unit_in"] <= 8
    assert (await client.get(url, headers=headers)).json()["units"] == {"spearman": 2}
    spearman = next(unit for unit in state["unit_types"] if unit["unit_type"] == "spearman")
    assert spearman["damage_against"]["knight"] == 75
    assert spearman["damage_from"]["swordsman"] == 25


@pytest.mark.asyncio
async def test_barracks_level_speeds_up_and_cancelling_gives_the_money_back(
    client: AsyncClient, session: AsyncSession
) -> None:
    user = User(email="owner@example.com", username="owner", is_verified=True)
    world = World()
    session.add_all([user, world])
    await session.commit()
    player = Player(user_id=user.id, world_id=world.id, nickname="owner", food=500, wood=500)
    session.add(player)
    await session.commit()
    castle = Territory(world_id=world.id, q=0, r=0, owner_id=player.id, has_castle=True)
    session.add(castle)
    await session.commit()
    session.add(Building(territory_id=castle.id, building_type="barracks", is_external=False, level=6, hp=100))
    await session.commit()
    headers = {"Authorization": f"Bearer {create_access_token(str(user.id))}"}
    url = f"/worlds/{world.id}/castles/{castle.id}/army"

    async def recruit(unit_type, amount):
        body = {"unit_type": unit_type, "amount": amount}
        return (await client.post(f"{url}/recruit", json=body, headers=headers)).json()

    await recruit("spearman", 2)
    queue = (await recruit("archer", 3))["queue"]
    # Level 6 trains 50% faster: 15 s -> 10 s, 18 s -> 12 s.
    assert [order["seconds_per_unit"] for order in queue] == [10, 12]

    state = (await client.delete(f"{url}/queue/{queue[0]['id']}", headers=headers)).json()

    assert [(order["unit_type"], order["next_unit_in"]) for order in state["queue"]] == [("archer", 12)]
    await session.refresh(player)
    assert (player.food, player.wood) == (500, 350)  # only the archers are still paid for
    assert (await client.delete(f"{url}/queue/{queue[0]['id']}", headers=headers)).status_code == 404
