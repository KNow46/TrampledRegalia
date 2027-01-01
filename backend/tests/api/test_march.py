from datetime import timedelta

import pytest
from httpx import AsyncClient
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.security import create_access_token
from app.game.hexes import distance, find_path
from app.models import Army, Player, Territory, User, World
from app.services.march import finish_due_marches


def test_path_is_shortest_and_goes_around_holes() -> None:
    hexes = {(q, r) for q in range(4) for r in range(3)}
    assert len(find_path((0, 0), (3, 2), hexes)) == distance((0, 0), (3, 2))
    assert find_path((0, 0), (2, 0), hexes - {(1, 0)}) == [(0, 1), (1, 1), (2, 0)]
    assert find_path((0, 0), (9, 9), hexes | {(9, 9)}) is None


async def _world(session: AsyncSession, units: dict[str, int]):
    """A row of five hexes and an army on the first one."""
    user = User(email="owner@example.com", username="owner", is_verified=True)
    world = World()
    session.add_all([user, world])
    await session.commit()
    player = Player(user_id=user.id, world_id=world.id, nickname="owner")
    session.add(player)
    await session.commit()
    row = [Territory(world_id=world.id, q=q, r=0) for q in range(5)]
    session.add_all(row)
    await session.commit()
    army = Army(owner_id=player.id, territory_id=row[0].id, units=units)
    session.add(army)
    await session.commit()
    headers = {"Authorization": f"Bearer {create_access_token(str(user.id))}"}
    return f"/worlds/{world.id}/armies", headers, [territory.id for territory in row], army.id


async def _pass(session: AsyncSession, seconds: float) -> None:
    """As if `seconds` had passed."""
    for army in (await session.exec(select(Army))).all():
        if army.arrives_at is not None:
            army.departed_at -= timedelta(seconds=seconds)
            army.arrives_at -= timedelta(seconds=seconds)
    await session.commit()


@pytest.mark.asyncio
async def test_army_marches_at_the_pace_of_its_slowest_unit(client: AsyncClient, session: AsyncSession) -> None:
    url, headers, row, army_id = await _world(session, {"knight": 1, "spearman": 1})  # 15 s per hex

    async def move(territory_id):
        response = await client.post(f"{url}/{army_id}/move", json={"territory_id": territory_id}, headers=headers)
        return response.json()["armies"][0]

    army = await move(row[3])
    assert (army["next_territory_id"], army["path"], army["seconds_per_hex"]) == (row[1], row[2:4], 15)
    assert 14 < army["arrives_in"] <= 15

    await _pass(session, 35)  # two hexes and a third of the next
    await finish_due_marches(session)
    army = (await client.get(url, headers=headers)).json()["armies"][0]
    assert (army["territory_id"], army["next_territory_id"], army["path"]) == (row[2], row[3], [])
    assert 0.3 < army["progress"] < 0.4

    # Back to the start: it turns around where it is.
    army = await move(row[0])
    assert (army["territory_id"], army["next_territory_id"]) == (row[3], row[2])
    assert 0.6 < army["progress"] < 0.7

    stopped = (await client.post(f"{url}/{army_id}/stop", headers=headers)).json()["armies"][0]
    assert stopped["arrives_in"] is None and stopped["next_territory_id"] == row[2]
    assert (await client.post(f"{url}/{army_id}/merge", headers=headers)).status_code == 409

    await move(row[0])
    await _pass(session, 100)
    army = (await client.get(url, headers=headers)).json()["armies"][0]
    assert (army["territory_id"], army["next_territory_id"], army["progress"]) == (row[0], None, 0)


@pytest.mark.asyncio
async def test_armies_split_and_merge(client: AsyncClient, session: AsyncSession) -> None:
    url, headers, row, army_id = await _world(session, {"knight": 3, "archer": 2})

    async def split(units):
        return await client.post(f"{url}/{army_id}/split", json={"units": units}, headers=headers)

    assert (await split({"knight": 4})).json() == {"detail": "Not enough units"}
    assert (await split({"knight": 3, "archer": 2})).json() == {"detail": "At least one unit has to stay"}
    assert (await split({"knight": -1})).status_code == 422
    assert (await split({})).status_code == 422

    armies = (await split({"knight": 3})).json()["armies"]
    assert [army["units"] for army in armies] == [{"archer": 2}, {"knight": 3}]
    assert [army["seconds_per_hex"] for army in armies] == [15, 10]

    merged = (await client.post(f"{url}/{army_id}/merge", headers=headers)).json()["armies"]
    assert [army["units"] for army in merged] == [{"archer": 2, "knight": 3}]
    assert (await client.post(f"{url}/999/stop", headers=headers)).status_code == 404


@pytest.mark.asyncio
async def test_others_see_armies_but_not_what_they_are_made_of(client: AsyncClient, session: AsyncSession) -> None:
    url, headers, row, army_id = await _world(session, {"knight": 3, "archer": 2})
    await client.post(f"{url}/{army_id}/move", json={"territory_id": row[3]}, headers=headers)
    other = User(email="other@example.com", username="other", is_verified=True)
    session.add(other)
    await session.commit()
    world_id = (await session.exec(select(World))).one().id
    session.add(Player(user_id=other.id, world_id=world_id, nickname="other"))
    await session.commit()
    other_headers = {"Authorization": f"Bearer {create_access_token(str(other.id))}"}

    army = (await client.get(url, headers=other_headers)).json()["armies"][0]

    assert (army["own"], army["owner"], army["size"]) == (False, "owner", 5)
    assert (army["units"], army["path"]) == ({}, [])
    assert army["next_territory_id"] == row[1] and army["arrives_in"] > 0
    assert (await client.post(f"{url}/{army_id}/stop", headers=other_headers)).status_code == 404
