import pytest
from httpx import AsyncClient
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.security import create_access_token
from app.models import Player, User, World


@pytest.mark.asyncio
async def test_player_sees_own_resources_rounded_down(client: AsyncClient, session: AsyncSession) -> None:
    user = User(email="owner@example.com", username="owner", is_verified=True)
    world = World()
    session.add_all([user, world])
    await session.commit()
    session.add(Player(user_id=user.id, world_id=world.id, nickname="owner", wood=12.9, gold=3))
    await session.commit()
    headers = {"Authorization": f"Bearer {create_access_token(str(user.id))}"}

    response = await client.get(f"/worlds/{world.id}/resources", headers=headers)

    assert response.json()["wood"] == {"amount": 12, "per_hour": 0}
    assert response.json()["gold"] == {"amount": 3, "per_hour": 0}
    assert (await client.get(f"/worlds/{world.id + 1}/resources", headers=headers)).status_code == 404
