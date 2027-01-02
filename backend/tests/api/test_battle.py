from datetime import timedelta

import pytest
from httpx import AsyncClient
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.security import create_access_token, utcnow
from app.game.battle import Fighter, fight_round
from app.models import Army, Battle, Player, PlayerRelation, Territory, User, World
from app.services.battle import run_battles


def test_damage_is_split_by_numbers_over_the_melee_units_first() -> None:
    archer = Fighter(army_id=1, player_id=1, side=0, units={"archer": 4})
    enemy = Fighter(army_id=2, player_id=2, side=1, units={"spearman": 3, "swordsman": 1, "catapult": 5})

    result = fight_round([archer, enemy], 2)

    dealt = {attack.target_type: attack.damage for attack in result.attacks if attack.player_id == 1}
    # 4 archers * 14 = 56: three quarters on the spearmen with 30% more, a quarter on the swordsman.
    assert dealt == {"spearman": pytest.approx(54.6), "swordsman": pytest.approx(14)}


def test_ranges_join_one_after_another() -> None:
    first = Fighter(army_id=1, player_id=1, side=0, units={"swordsman": 1, "archer": 1, "catapult": 1})
    second = Fighter(army_id=2, player_id=2, side=1, units={"swordsman": 1})

    def who(round_number: int) -> set[str]:
        attacks = fight_round([first, second], round_number).attacks
        return {attack.unit_type for attack in attacks if attack.player_id == 1}

    assert who(1) == {"catapult"}
    assert who(2) == {"catapult", "archer"}
    assert who(3) == who(9) == {"catapult", "archer", "swordsman"}


def test_wounds_add_up_and_hunger_weakens() -> None:
    attacker = Fighter(army_id=1, player_id=1, side=0, units={"swordsman": 5}, hunger=50)  # 40 damage
    target = Fighter(army_id=2, player_id=2, side=1, units={"swordsman": 2}, wounds={"swordsman": 90})

    result = fight_round([attacker, target], 3)

    assert result.losses[2] == {"swordsman": 1}  # 130 of 120 hp
    assert result.wounds[2] == {"swordsman": pytest.approx(10)}


async def _world(session: AsyncSession, *, enemies: bool = True, castle: bool = False):
    """Two players with an army each on the same hex."""
    users = [User(email=f"{name}@example.com", username=name, is_verified=True) for name in ("anna", "bob")]
    world = World()
    session.add_all([*users, world])
    await session.commit()
    players = [Player(user_id=user.id, world_id=world.id, nickname=user.username) for user in users]
    row = [Territory(world_id=world.id, q=q, r=0, has_castle=castle and q == 0) for q in range(3)]
    session.add_all([*players, *row])
    await session.commit()
    if enemies:
        session.add(PlayerRelation(player_id=players[0].id, target_id=players[1].id, stance="enemy"))
    session.add_all(
        [
            Army(owner_id=players[0].id, territory_id=row[0].id, units={"knight": 3}),
            Army(owner_id=players[1].id, territory_id=row[0].id, units={"archer": 2}),
        ]
    )
    await session.commit()
    anna, bob = ({"Authorization": f"Bearer {create_access_token(str(user.id))}"} for user in users)
    return f"/worlds/{world.id}", anna, bob, [territory.id for territory in row]


async def _next_round(session: AsyncSession) -> None:
    for battle in (await session.exec(select(Battle))).all():
        if battle.next_round_at is not None:
            battle.next_round_at = utcnow() - timedelta(seconds=1)
    await session.commit()
    await run_battles(session)


@pytest.mark.asyncio
async def test_enemies_fight_to_the_end_and_get_a_report(client: AsyncClient, session: AsyncSession) -> None:
    url, anna, bob, row = await _world(session)
    await run_battles(session)

    armies = (await client.get(f"{url}/armies", headers=anna)).json()["armies"]
    assert [army["fighting"] for army in armies] == [True, True]
    move = await client.post(f"{url}/armies/{armies[0]['id']}/move", json={"territory_id": row[2]}, headers=anna)
    assert move.json() == {"detail": "The army is fighting"}
    assert (await client.get(f"{url}/reports", headers=anna)).json() == {"reports": []}

    for _ in range(6):
        await _next_round(session)

    armies = (await client.get(f"{url}/armies", headers=anna)).json()["armies"]
    assert [(army["owner"], army["fighting"]) for army in armies] == [("anna", False)]
    [summary] = (await client.get(f"{url}/reports", headers=bob)).json()["reports"]
    assert (summary["outcome"], summary["players"], summary["seen"]) == ("defeat", ["anna"], False)
    report = (await client.get(f"{url}/reports/{summary['id']}", headers=anna)).json()
    assert report["outcome"] == "victory"
    # Nothing long-range in the first round; only the archers shoot in the second.
    assert report["rounds"][0]["attacks"] == []
    assert [attack["unit_type"] for attack in report["rounds"][1]["attacks"]] == ["archer"]
    assert {side["nickname"]: side["survivors"] for side in report["sides"]}["bob"] == {}


@pytest.mark.asyncio
@pytest.mark.parametrize("options", [{"enemies": False}, {"castle": True}])
async def test_no_battle(client: AsyncClient, session: AsyncSession, options: dict[str, bool]) -> None:
    await _world(session, **options)
    await run_battles(session)
    assert (await session.exec(select(Battle))).all() == []


@pytest.mark.asyncio
async def test_a_draw_when_both_armies_die(client: AsyncClient, session: AsyncSession) -> None:
    url, anna, bob, _ = await _world(session)
    # Equal armies: they deal the same damage at once.
    for army in (await session.exec(select(Army))).all():
        army.units = {"swordsman": 1}
    await session.commit()
    await run_battles(session)

    for _ in range(12):
        await _next_round(session)

    for headers in (anna, bob):
        [summary] = (await client.get(f"{url}/reports", headers=headers)).json()["reports"]
        assert summary["outcome"] == "draw"


@pytest.mark.asyncio
async def test_truce_ends_the_battle(client: AsyncClient, session: AsyncSession) -> None:
    url, anna, _, _ = await _world(session)
    await run_battles(session)
    await session.delete((await session.exec(select(PlayerRelation))).one())
    await session.commit()

    await _next_round(session)

    armies = (await client.get(f"{url}/armies", headers=anna)).json()["armies"]
    assert [army["fighting"] for army in armies] == [False, False]
    [summary] = (await client.get(f"{url}/reports", headers=anna)).json()["reports"]
    assert summary["outcome"] == "undecided"


@pytest.mark.asyncio
async def test_reinforcements_join_the_battle_and_its_report(client: AsyncClient, session: AsyncSession) -> None:
    url, anna, _, row = await _world(session)
    await run_battles(session)
    await _next_round(session)
    first = (await session.exec(select(Army).order_by(Army.id))).first()
    owner_id = first.owner_id
    session.add(Army(owner_id=owner_id, territory_id=row[0], units={"swordsman": 4}))
    await session.commit()

    for _ in range(6):
        await _next_round(session)

    [summary] = (await client.get(f"{url}/reports", headers=anna)).json()["reports"]
    report = (await client.get(f"{url}/reports/{summary['id']}", headers=anna)).json()
    arrivals = {entry["number"]: entry["arrivals"] for entry in report["rounds"] if entry["arrivals"]}
    assert arrivals == {2: [{"player_id": owner_id, "units": {"swordsman": 4}}]}


@pytest.mark.asyncio
async def test_third_player_joins_against_the_one_it_touched(client: AsyncClient, session: AsyncSession) -> None:
    url, anna, _, row = await _world(session)
    await run_battles(session)
    anna_army, bob_army = (await session.exec(select(Army).order_by(Army.id))).all()
    anna_id, bob_id = anna_army.owner_id, bob_army.owner_id
    world_id = (await session.exec(select(World))).one().id
    carl_user = User(email="carl@example.com", username="carl", is_verified=True)
    session.add(carl_user)
    await session.commit()
    carl = Player(user_id=carl_user.id, world_id=world_id, nickname="carl")
    session.add(carl)
    await session.commit()
    # An enemy of both, who reaches bob's army: it is anna's that stands away.
    for other_id in (anna_id, bob_id):
        session.add(PlayerRelation(player_id=carl.id, target_id=other_id, stance="enemy"))
    bob_army.territory_id = row[1]
    session.add(Army(owner_id=carl.id, territory_id=row[1], units={"knight": 10}))
    await session.commit()
    await run_battles(session)

    for _ in range(12):
        await _next_round(session)

    [summary] = (await client.get(f"{url}/reports", headers=anna)).json()["reports"]
    report = (await client.get(f"{url}/reports/{summary['id']}", headers=anna)).json()
    assert {side["nickname"]: side["ally"] for side in report["sides"]} == {"anna": True, "bob": False, "carl": True}
    # Carl and bob are enemies too, but carl stands with anna and never hits her.
    hits = {(attack["player_id"], attack["target_id"]) for entry in report["rounds"] for attack in entry["attacks"]}
    assert (carl.id, bob_id) in hits and (carl.id, anna_id) not in hits
