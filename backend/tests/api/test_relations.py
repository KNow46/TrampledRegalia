import pytest
from httpx import AsyncClient
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.security import create_access_token
from app.game.relations import Relation, mutual_relation, resolve_relation
from app.models import Player, User, World


def test_one_side_makes_enemies_but_not_allies() -> None:
    assert mutual_relation("ally", "enemy") == Relation.ENEMY
    assert mutual_relation(None, "enemy") == Relation.ENEMY
    assert mutual_relation("ally", None) == Relation.NEUTRAL
    assert mutual_relation("ally", "ally") == Relation.ALLY


def test_first_layer_that_is_not_neutral_decides() -> None:
    # Personally neutral, but the tribes are at war.
    assert resolve_relation([Relation.NEUTRAL, Relation.ENEMY]) == Relation.ENEMY
    assert resolve_relation([Relation.ALLY, Relation.ENEMY]) == Relation.ALLY
    assert resolve_relation([]) == Relation.NEUTRAL


async def _world(session: AsyncSession):
    users = [User(email=f"{name}@example.com", username=name, is_verified=True) for name in ("anna", "bob")]
    world = World()
    session.add_all([*users, world])
    await session.commit()
    players = [Player(user_id=user.id, world_id=world.id, nickname=user.username) for user in users]
    session.add_all(players)
    await session.commit()
    anna, bob = ({"Authorization": f"Bearer {create_access_token(str(user.id))}"} for user in users)
    return f"/worlds/{world.id}/relations", anna, bob, [player.id for player in players]


@pytest.mark.asyncio
async def test_alliance_needs_both_and_war_only_one(client: AsyncClient, session: AsyncSession) -> None:
    url, anna, bob, (anna_id, bob_id) = await _world(session)

    async def declare(headers, nickname, stance):
        response = await client.put(url, json={"nickname": nickname, "stance": stance}, headers=headers)
        return response.json()["relations"][0]

    async def seen_by(headers):
        return (await client.get(url, headers=headers)).json()["relations"]

    assert (await declare(anna, "bob", "ally"))["relation"] == "neutral"
    assert (await seen_by(bob))[0]["received"] == "ally"
    assert (await declare(bob, "anna", "ally"))["relation"] == "ally"

    assert (await declare(anna, "bob", "enemy"))["relation"] == "enemy"
    assert (await seen_by(bob))[0]["relation"] == "enemy"

    # Taking it back leaves only what the other side declared.
    response = await client.delete(f"{url}/{bob_id}", headers=anna)
    assert response.json()["relations"][0]["relation"] == "neutral"
    await client.delete(f"{url}/{anna_id}", headers=bob)
    assert await seen_by(anna) == []


@pytest.mark.asyncio
async def test_only_other_players_of_the_world(client: AsyncClient, session: AsyncSession) -> None:
    url, anna, _, _ = await _world(session)
    for nickname, code in (("anna", 409), ("nobody", 404)):
        response = await client.put(url, json={"nickname": nickname, "stance": "enemy"}, headers=anna)
        assert response.status_code == code
