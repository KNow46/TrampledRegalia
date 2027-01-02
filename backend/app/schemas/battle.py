from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel


class Outcome(StrEnum):
    """For the viewing player."""

    VICTORY = "victory"  # has units left and the other side lost everything
    DEFEAT = "defeat"  # lost everything, and the other side did not
    DRAW = "draw"  # both sides lost everything
    UNDECIDED = "undecided"  # ended without that, e.g. by a truce


class ReportSummary(BaseModel):
    id: int
    finished_at: datetime
    q: int
    r: int
    players: list[str]  # nicknames of the enemies
    outcome: Outcome
    seen: bool


class ReportsRead(BaseModel):
    reports: list[ReportSummary]


class SideRead(BaseModel):
    """All units one player had in the battle."""

    player_id: int
    ally: bool  # on the side of the viewing player, who is one of these too
    nickname: str
    units: dict[str, int]  # brought into the battle
    survivors: dict[str, int]


class AttackRead(BaseModel):
    player_id: int
    unit_type: str
    count: int
    target_id: int
    target_type: str
    damage: int
    bonus: int


class LossRead(BaseModel):
    player_id: int
    unit_type: str
    amount: int


class ArrivalRead(BaseModel):
    """An army that joined a battle already going on."""

    player_id: int
    units: dict[str, int]


class RoundRead(BaseModel):
    number: int
    ranges: list[str]  # who could attack
    arrivals: list[ArrivalRead]  # joined just before this round
    attacks: list[AttackRead]
    losses: list[LossRead]


class ReportRead(ReportSummary):
    sides: list[SideRead]
    rounds: list[RoundRead]
