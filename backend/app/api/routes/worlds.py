from math import ceil

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlmodel.ext.asyncio.session import AsyncSession

from app.api.deps import get_current_verified_user
from app.core.security import utcnow
from app.db.session import get_session
from app.game.buildings import upgrade_seconds
from app.models import Building, Player, Territory, User
from app.repositories.worlds import (
    get_field_buildings,
    get_players_in_active_worlds,
    get_territories,
    get_world_nicknames,
)
from app.schemas.army import ArmiesRead, ArmyRead, MoveRequest, RecruitRequest, SplitRequest
from app.schemas.battle import ReportRead, ReportsRead
from app.schemas.events import ConstructionStarted
from app.schemas.relations import DeclareRequest, RelationsRead
from app.schemas.world import (
    BuildingsRead,
    ConstructionRead,
    ResourceRead,
    ResourcesRead,
    TerritoryRead,
    WorldMapRead,
    WorldRead,
)
from app.services import events
from app.services.army import cancel_order, read_army_state, recruit
from app.services.buildings import read_castle_state, read_field_state, start_upgrade
from app.services.march import merge_armies, move_army, read_armies, split_army, stop_army
from app.services.production import read_production_rates, settle_player
from app.services.relations import declare, read_relations, withdraw
from app.services.reports import read_report, read_reports

router = APIRouter(prefix="/worlds", tags=["worlds"])


@router.get("", response_model=list[WorldRead])
async def list_my_worlds(
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> list[WorldRead]:
    players = await get_players_in_active_worlds(session, current_user.id)
    return [WorldRead(id=player.world_id, nickname=player.nickname) for player in players]


async def _require_player(session: AsyncSession, user: User, world_id: int) -> Player:
    players = await get_players_in_active_worlds(session, user.id)
    player = next((player for player in players if player.world_id == world_id), None)
    if player is None:
        # The same answer for a missing world and someone else's world.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="World not found")
    return player


def _territory_read(territory: Territory, building: Building | None, player_id: int) -> TerritoryRead:
    read = TerritoryRead.model_validate(territory)
    if building is None:
        return read
    now = utcnow()
    finishes_at = building.upgrade_finishes_at
    # A new building shows once it is ready, also if that is not saved yet.
    if building.level > 0 or (finishes_at is not None and finishes_at <= now):
        read.building_type = building.building_type
    if territory.owner_id == player_id and finishes_at is not None and finishes_at > now:
        read.construction = ConstructionRead(
            building_type=building.building_type,
            duration_seconds=upgrade_seconds(building.building_type, building.level + 1),
            remaining_seconds=ceil((finishes_at - now).total_seconds()),
        )
    return read


@router.get("/{world_id}/map", response_model=WorldMapRead)
async def read_world_map(
    world_id: int,
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> WorldMapRead:
    player = await _require_player(session, current_user, world_id)
    territories = await get_territories(session, world_id)
    buildings = await get_field_buildings(session, world_id)
    return WorldMapRead(
        player_id=player.id,
        players=await get_world_nicknames(session, world_id),
        territories=[_territory_read(territory, buildings.get(territory.id), player.id) for territory in territories],
    )


@router.get("/{world_id}/events", response_class=StreamingResponse)
async def read_world_events(
    world_id: int,
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> StreamingResponse:
    player = await _require_player(session, current_user, world_id)
    # Otherwise the database connection would be held as long as the stream is open.
    await session.close()
    return StreamingResponse(
        events.stream(world_id, player.id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/{world_id}/resources", response_model=ResourcesRead)
async def read_resources(
    world_id: int,
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> ResourcesRead:
    player = await _require_player(session, current_user, world_id)
    player_id = player.id
    await settle_player(session, player_id)
    await session.refresh(player)
    rates = await read_production_rates(session, player_id)
    return ResourcesRead(
        hunger=round(player.hunger),
        **{
            name: ResourceRead(amount=int(getattr(player, name)), per_hour=rates[name])
            for name in ("wood", "stone", "food", "iron", "gold")
        },
    )


async def _require_castle(session: AsyncSession, user: User, world_id: int, territory_id: int) -> Player:
    """The player, if they own this castle."""
    player = await _require_player(session, user, world_id)
    castle = await session.get(Territory, territory_id)
    if castle is None or castle.world_id != world_id or castle.owner_id != player.id or not castle.has_castle:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Castle not found")
    return player


@router.get("/{world_id}/castles/{territory_id}", response_model=BuildingsRead)
async def read_castle(
    world_id: int,
    territory_id: int,
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> BuildingsRead:
    await _require_castle(session, current_user, world_id, territory_id)
    return await read_castle_state(session, territory_id)


@router.post("/{world_id}/castles/{territory_id}/buildings/{building_type}/upgrade", response_model=BuildingsRead)
async def upgrade_building(
    world_id: int,
    territory_id: int,
    building_type: str,
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> BuildingsRead:
    player = await _require_castle(session, current_user, world_id, territory_id)
    await start_upgrade(session, player.id, territory_id, building_type, is_external=False)
    return await read_castle_state(session, territory_id)


@router.get("/{world_id}/castles/{territory_id}/army", response_model=ArmyRead)
async def read_army(
    world_id: int,
    territory_id: int,
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> ArmyRead:
    player = await _require_castle(session, current_user, world_id, territory_id)
    return await read_army_state(session, player.id, territory_id)


@router.post("/{world_id}/castles/{territory_id}/army/recruit", response_model=ArmyRead)
async def recruit_units(
    world_id: int,
    territory_id: int,
    payload: RecruitRequest,
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> ArmyRead:
    player = await _require_castle(session, current_user, world_id, territory_id)
    player_id = player.id
    await recruit(session, player_id, territory_id, payload.unit_type, payload.amount)
    return await read_army_state(session, player_id, territory_id)


@router.delete("/{world_id}/castles/{territory_id}/army/queue/{order_id}", response_model=ArmyRead)
async def cancel_recruitment(
    world_id: int,
    territory_id: int,
    order_id: int,
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> ArmyRead:
    player = await _require_castle(session, current_user, world_id, territory_id)
    player_id = player.id
    await cancel_order(session, player_id, territory_id, order_id)
    return await read_army_state(session, player_id, territory_id)


async def _require_field(
    session: AsyncSession, user: User, world_id: int, territory_id: int
) -> tuple[Player, Territory]:
    """The player and the territory, if they own it and no castle stands on it."""
    player = await _require_player(session, user, world_id)
    territory = await session.get(Territory, territory_id)
    if territory is None or territory.world_id != world_id or territory.owner_id != player.id or territory.has_castle:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Territory not found")
    return player, territory


@router.get("/{world_id}/territories/{territory_id}", response_model=BuildingsRead)
async def read_territory(
    world_id: int,
    territory_id: int,
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> BuildingsRead:
    player, territory = await _require_field(session, current_user, world_id, territory_id)
    return await read_field_state(session, player.id, territory)


@router.post("/{world_id}/territories/{territory_id}/buildings/{building_type}/upgrade", response_model=BuildingsRead)
async def upgrade_field_building(
    world_id: int,
    territory_id: int,
    building_type: str,
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> BuildingsRead:
    player, territory = await _require_field(session, current_user, world_id, territory_id)
    player_id = player.id
    await start_upgrade(session, player_id, territory_id, building_type, is_external=True)
    await session.refresh(territory)
    state = await read_field_state(session, player_id, territory)
    upgrade = next(item.upgrade for item in state.buildings if item.building_type == building_type)
    # For the player's other open pages. Nobody else learns of it before it is built.
    if upgrade and upgrade.remaining_seconds is not None:
        started = ConstructionStarted(
            territory_id=territory_id,
            building_type=building_type,
            duration_seconds=upgrade.duration_seconds,
            remaining_seconds=upgrade.remaining_seconds,
        )
        events.publish(world_id, started, player_ids=[player_id])
    return state


async def _player_ids(session: AsyncSession, user: User, world_id: int) -> tuple[int, int]:
    """(player id, world id); plain numbers, which survive the commits of the army services."""
    player = await _require_player(session, user, world_id)
    return player.id, player.world_id


@router.get("/{world_id}/armies", response_model=ArmiesRead)
async def read_map_armies(
    world_id: int,
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> ArmiesRead:
    player = await _player_ids(session, current_user, world_id)
    # So that the units trained by now are already on the map.
    await settle_player(session, player[0])
    return await read_armies(session, player)


@router.post("/{world_id}/armies/{army_id}/move", response_model=ArmiesRead)
async def move(
    world_id: int,
    army_id: int,
    payload: MoveRequest,
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> ArmiesRead:
    player = await _player_ids(session, current_user, world_id)
    await move_army(session, player, army_id, payload.territory_id)
    return await read_armies(session, player)


@router.post("/{world_id}/armies/{army_id}/stop", response_model=ArmiesRead)
async def stop(
    world_id: int,
    army_id: int,
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> ArmiesRead:
    player = await _player_ids(session, current_user, world_id)
    await stop_army(session, player, army_id)
    return await read_armies(session, player)


@router.post("/{world_id}/armies/{army_id}/split", response_model=ArmiesRead)
async def split(
    world_id: int,
    army_id: int,
    payload: SplitRequest,
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> ArmiesRead:
    player = await _player_ids(session, current_user, world_id)
    await split_army(session, player, army_id, payload.units)
    return await read_armies(session, player)


@router.post("/{world_id}/armies/{army_id}/merge", response_model=ArmiesRead)
async def merge(
    world_id: int,
    army_id: int,
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> ArmiesRead:
    player = await _player_ids(session, current_user, world_id)
    await merge_armies(session, player, army_id)
    return await read_armies(session, player)


@router.get("/{world_id}/relations", response_model=RelationsRead)
async def read_player_relations(
    world_id: int,
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> RelationsRead:
    player_id, _ = await _player_ids(session, current_user, world_id)
    return await read_relations(session, player_id)


@router.put("/{world_id}/relations", response_model=RelationsRead)
async def declare_relation(
    world_id: int,
    payload: DeclareRequest,
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> RelationsRead:
    player = await _player_ids(session, current_user, world_id)
    await declare(session, player, payload.nickname, payload.stance)
    return await read_relations(session, player[0])


@router.delete("/{world_id}/relations/{other_id}", response_model=RelationsRead)
async def withdraw_relation(
    world_id: int,
    other_id: int,
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> RelationsRead:
    player = await _player_ids(session, current_user, world_id)
    await withdraw(session, player, other_id)
    return await read_relations(session, player[0])


@router.get("/{world_id}/reports", response_model=ReportsRead)
async def read_battle_reports(
    world_id: int,
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> ReportsRead:
    player_id, _ = await _player_ids(session, current_user, world_id)
    return await read_reports(session, player_id)


@router.get("/{world_id}/reports/{battle_id}", response_model=ReportRead)
async def read_battle_report(
    world_id: int,
    battle_id: int,
    current_user: User = Depends(get_current_verified_user),
    session: AsyncSession = Depends(get_session),
) -> ReportRead:
    player_id, _ = await _player_ids(session, current_user, world_id)
    return await read_report(session, player_id, battle_id)
