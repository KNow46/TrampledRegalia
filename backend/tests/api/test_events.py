import asyncio
from datetime import timedelta

import pytest
from httpx import AsyncClient
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.security import create_access_token, utcnow
from app.models import Building, Player, Territory, User, World
from app.schemas.events import TerritoryChanged
from app.services import events
from app.services.production import finish_due_constructions


@pytest.mark.asyncio
async def test_other_players_hear_about_a_building_only_when_it_is_ready(
    client: AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The test client reads a response to its end, so the stream has to be short.
    monkeypatch.setattr(events, "STREAM_SECONDS", 0.5)
    users = [User(email=f"{name}@example.com", username=name, is_verified=True) for name in ("builder", "watcher")]
    world, other_world = World(), World()
    session.add_all([*users, world, other_world])
    await session.commit()
    builder, watcher = (Player(user_id=user.id, world_id=world.id, nickname=user.username) for user in users)
    session.add_all([builder, watcher])
    await session.commit()
    field = Territory(world_id=world.id, q=0, r=0, owner_id=builder.id)
    session.add(field)
    await session.commit()
    field_id, world_id, other_world_id = field.id, world.id, other_world.id
    builder_headers, watcher_headers = (
        {"Authorization": f"Bearer {create_access_token(str(user.id))}"} for user in users
    )

    listening = asyncio.create_task(client.get(f"/worlds/{world_id}/events", headers=watcher_headers))
    async with asyncio.timeout(5):
        while world_id not in events._subscribers:
            await asyncio.sleep(0.01)
    await client.post(f"/worlds/{world_id}/territories/{field_id}/buildings/farm/upgrade", headers=builder_headers)
    building = (await session.exec(select(Building))).one()
    building.upgrade_finishes_at = utcnow() - timedelta(seconds=1)
    session.add(building)
    await session.commit()
    await finish_due_constructions(session)
    response = await listening

    assert response.headers["content-type"].startswith("text/event-stream")
    assert TerritoryChanged(territory_id=field_id, building_type="farm").model_dump_json() in response.text
    assert "construction_started" not in response.text
    assert response.text.count("data:") == 1
    assert not events._subscribers
    assert (await client.get(f"/worlds/{other_world_id}/events", headers=watcher_headers)).status_code == 404


@pytest.mark.asyncio
async def test_private_event_reaches_only_the_named_players() -> None:
    event = TerritoryChanged(territory_id=1, building_type="farm")

    with events._subscribe(1, player_id=10) as named, events._subscribe(1, player_id=20) as other:
        events.publish(1, event, player_ids=[10])

        assert named.get_nowait() == event
        assert other.empty()
