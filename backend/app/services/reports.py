"""Reports of finished battles."""

from collections import Counter

from fastapi import HTTPException, status
from sqlmodel.ext.asyncio.session import AsyncSession

from app.game.battle import attackers_in
from app.game.units import Range
from app.models import Battle, BattleParticipant
from app.repositories.battle import get_reports
from app.repositories.relations import get_nicknames
from app.schemas.battle import ArrivalRead, Outcome, ReportRead, ReportsRead, ReportSummary, RoundRead, SideRead
from app.services.battle import army_sides

REPORT_LIMIT = 30


def _sides(log: dict) -> dict[int, tuple[Counter[str], Counter[str]]]:
    """Player id -> units brought and units left."""
    brought: dict[int, Counter[str]] = {}
    for army in log["armies"]:
        brought.setdefault(army["player_id"], Counter()).update(army["units"])
    lost: dict[int, Counter[str]] = {player_id: Counter() for player_id in brought}
    for entry in log["rounds"]:
        for loss in entry["losses"]:
            lost[loss["player_id"]][loss["unit_type"]] += loss["amount"]
    return {player_id: (units, units - lost[player_id]) for player_id, units in brought.items()}


def _allies(log: dict, player_id: int) -> set[int]:
    """The players on the side of this one, who is among them."""
    sides = army_sides(log)
    player_sides = {army["player_id"]: sides[army["army_id"]] for army in log["armies"]}
    return {other for other, side in player_sides.items() if side == player_sides[player_id]}


def _summary(battle: Battle, seen: bool, player_id: int, nicknames: dict[int, str]) -> ReportSummary:
    sides = _sides(battle.log)
    survivors = sides[player_id][1]
    allies = _allies(battle.log, player_id)
    enemies_left = any(left for other, (_, left) in sides.items() if other not in allies)
    if not enemies_left and not any(left for _, left in sides.values()):
        outcome = Outcome.DRAW
    elif not survivors:
        outcome = Outcome.DEFEAT
    elif not enemies_left:
        outcome = Outcome.VICTORY
    else:
        outcome = Outcome.UNDECIDED
    return ReportSummary(
        id=battle.id,
        finished_at=battle.finished_at,
        q=battle.q,
        r=battle.r,
        # A player may be gone from the world by now.
        players=[nicknames.get(other, "?") for other in sides if other not in allies],
        outcome=outcome,
        seen=seen,
    )


async def _nicknames(session: AsyncSession, battles: list[Battle]) -> dict[int, str]:
    return await get_nicknames(session, {army["player_id"] for battle in battles for army in battle.log["armies"]})


async def read_reports(session: AsyncSession, player_id: int) -> ReportsRead:
    reports = await get_reports(session, player_id, REPORT_LIMIT)
    nicknames = await _nicknames(session, [battle for battle, _ in reports])
    return ReportsRead(reports=[_summary(battle, seen, player_id, nicknames) for battle, seen in reports])


def _arrivals(log: dict, round_number: int) -> list[ArrivalRead]:
    # Those there before the first round count as there from the start.
    return [
        ArrivalRead(player_id=army["player_id"], units=army["units"])
        for army in log["armies"]
        # Missing in battles fought before it was noted down.
        if army.get("joined_round", 0) and army["joined_round"] == round_number - 1
    ]


async def read_report(session: AsyncSession, player_id: int, battle_id: int) -> ReportRead:
    """Also marks it as seen."""
    participant = await session.get(BattleParticipant, (battle_id, player_id))
    battle = await session.get(Battle, battle_id, populate_existing=True) if participant else None
    if battle is None or battle.finished_at is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    nicknames = await _nicknames(session, [battle])
    allies = _allies(battle.log, player_id)
    report = ReportRead(
        **_summary(battle, True, player_id, nicknames).model_dump(),
        sides=[
            SideRead(
                player_id=other,
                ally=other in allies,
                nickname=nicknames.get(other, "?"),
                units=units,
                survivors=left,
            )
            for other, (units, left) in _sides(battle.log).items()
        ],
        rounds=[
            RoundRead(
                **entry,
                ranges=[item for item in Range if item in attackers_in(entry["number"])],
                arrivals=_arrivals(battle.log, entry["number"]),
            )
            for entry in battle.log["rounds"]
        ],
    )
    participant.seen = True
    session.add(participant)
    await session.commit()
    return report
