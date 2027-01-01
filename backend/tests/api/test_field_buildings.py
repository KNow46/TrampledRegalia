import pytest
from httpx import AsyncClient
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.security import create_access_token
from app.models import Player, Territory, User, World


@pytest.mark.asyncio
async def test_field_building_needs_own_territory_and_right_terrain(
    client: AsyncClient, session: AsyncSession
) -> None:
    user = User(email="owner@example.com", username="owner", is_verified=True)
    world = World()
    session.add_all([user, world])
    await session.commit()
    player = Player(user_id=user.id, world_id=world.id, nickname="owner")
    session.add(player)
    await session.commit()
    plain = Territory(world_id=world.id, q=0, r=0, owner_id=player.id)
    gold = Territory(world_id=world.id, q=1, r=0, owner_id=player.id, terrain="gold")
    foreign = Territory(world_id=world.id, q=2, r=0, terrain="gold")
    castle = Territory(world_id=world.id, q=3, r=0, owner_id=player.id, has_castle=True)
    session.add_all([plain, gold, foreign, castle])
    await session.commit()
    headers = {"Authorization": f"Bearer {create_access_token(str(user.id))}"}
    plain_id, gold_id, foreign_id, castle_id = plain.id, gold.id, foreign.id, castle.id
    url = f"/worlds/{world.id}/territories"
    map_url = f"/worlds/{world.id}/map"

    async def options(territory_id):
        response = await client.get(f"{url}/{territory_id}", headers=headers)
        return [item["building_type"] for item in response.json()["buildings"]]

    async def build(territory_id, building_type):
        return await client.post(f"{url}/{territory_id}/buildings/{building_type}/upgrade", headers=headers)

    assert "gold_mine" not in await options(plain_id)
    assert "gold_mine" in await options(gold_id)
    assert (await build(plain_id, "gold_mine")).status_code == 409
    assert (await build(foreign_id, "gold_mine")).status_code == 404
    assert (await build(castle_id, "farm")).status_code == 404
    assert (await build(plain_id, "well")).status_code == 404

    assert (await build(gold_id, "gold_mine")).status_code == 200
    assert await options(gold_id) == ["gold_mine"]
    assert (await build(gold_id, "farm")).json() == {"detail": "This territory already has a building"}

    tiles = (await client.get(map_url, headers=headers)).json()["territories"]
    tile = next(tile for tile in tiles if tile["id"] == gold_id)
    assert tile["building_type"] is None  # not built yet
    assert tile["construction"]["building_type"] == "gold_mine"
    assert 0 < tile["construction"]["remaining_seconds"] <= tile["construction"]["duration_seconds"]
