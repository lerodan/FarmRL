import numpy as np
import pytest

from farm.config import CritterConfig, FarmConfig, FoxConfig, RoundConfig
from farm.sim.critters import DeathCause, random_population
from farm.sim.foxes import Foxes, catch, chase, chase_turning, move_toward
from farm.sim.layout import FarmLayout
from farm.sim.world import World
from tests.test_critters import (
    EAST,
    NO_APPLES,
    SATURATED,
    constant_genomes,
    placed_world,
    put_apple,
)

OPENINGS = [[25, 25], [2125, 25], [25, 1175], [2125, 1175]]
ENTRIES = [[70, 70], [2080, 70], [70, 1130], [2080, 1130]]
LOW, HIGH = np.array([70.0, 70.0]), np.array([2080.0, 1130.0])
"""Where a fox's center may be once inside, by default."""
REACH = 34.0
AFTER_GRACE = 91


def foxes_for(config: FarmConfig | None = None) -> Foxes:
    config = config or FarmConfig()
    return Foxes(config, FarmLayout.from_config(config.world))


def points(*xy) -> np.ndarray:
    return np.array(xy, dtype=float).reshape(-1, 2)


# --- 3.1 fox state ---


def test_foxes_at_the_openings():
    config = FarmConfig()
    world = World(config, seed=0, genomes=random_population(config, 0))
    assert world.foxes.count == 4
    assert world.foxes.pos.tolist() == OPENINGS
    assert not world.foxes.inside.any()
    assert not world.foxes.rest.any()


def test_a_fifth_fox_starts_over_at_the_top_left():
    foxes = foxes_for(FarmConfig(foxes=FoxConfig(count=5)))
    assert foxes.pos.tolist() == OPENINGS + [OPENINGS[0]]


def test_entry_points():
    foxes = foxes_for()
    assert foxes.entry.tolist() == ENTRIES
    assert foxes.low.tolist() == LOW.tolist()
    assert foxes.high.tolist() == HIGH.tolist()


def test_no_foxes():
    foxes = foxes_for(FarmConfig(foxes=FoxConfig(count=0)))
    assert foxes.count == 0
    assert foxes.pos.shape == (0, 2)
    caught = foxes.hunt(AFTER_GRACE, points((1000, 600)), np.array([True]), 14.0)
    assert caught.size == 0


def test_the_empty_farm_has_no_foxes():
    assert World(FarmConfig(), seed=0).foxes is None


# --- 3.2 walking in and chasing ---


def test_move_toward():
    moved = move_toward(points((0, 0), (10, 10)), points((30, 40), (12, 10)), 5.0)
    assert moved.tolist() == [[3.0, 4.0], [12.0, 10.0]]  # 5 units along the line; arrives


def test_nearest_critter():
    moved = chase(points((1000, 600)), points((1100, 600), (900, 450)), np.array([1, 1], bool),
                  5.0, LOW, HIGH)  # fmt: skip
    assert moved.tolist() == [[1005.0, 600.0]]


def test_dead_critters_are_not_chased():
    moved = chase(points((1000, 600)), points((1100, 600), (1000, 400)), np.array([0, 1], bool),
                  5.0, LOW, HIGH)  # fmt: skip
    assert moved.tolist() == [[1000.0, 595.0]]


def test_equal_distances_go_to_the_first_critter():
    alive = np.array([1, 1], bool)
    east_first = chase(points((1000, 600)), points((1100, 600), (900, 600)), alive, 5.0, LOW, HIGH)
    west_first = chase(points((1000, 600)), points((900, 600), (1100, 600)), alive, 5.0, LOW, HIGH)
    assert east_first.tolist() == [[1005.0, 600.0]]
    assert west_first.tolist() == [[995.0, 600.0]]


def test_no_critters_left():
    start = points((1000, 600), (300, 300))
    moved = chase(start, points((1100, 600)), np.array([False]), 5.0, LOW, HIGH)
    assert np.array_equal(moved, start)


def test_a_fox_stops_at_the_fence():
    # The critter stands against the left fence, where a fox's center cannot go.
    moved = chase(points((72, 600)), points((64, 600)), np.array([True]), 5.0, LOW, HIGH)
    assert moved.tolist() == [[70.0, 600.0]]


def test_arriving_at_the_entry_point_brings_a_fox_inside():
    foxes = foxes_for()
    foxes.pos[0] = (67, 67)  # about 4.2 units from its entry point (70, 70)
    far_away = points((1000, 600))
    foxes.hunt(AFTER_GRACE, far_away, np.array([True]), 14.0)
    assert foxes.pos[0].tolist() == [70.0, 70.0]
    assert foxes.inside.tolist() == [True, False, False, False]


# --- 3.3 catching ---


def test_touching_a_critter():
    foxes, caught = catch(points((1000, 600)), points((1030, 600)), np.array([True]), REACH)
    assert (foxes.tolist(), caught.tolist()) == ([0], [0])


def test_out_of_reach():
    foxes, caught = catch(points((1000, 600)), points((1035, 600)), np.array([True]), REACH)
    assert foxes.size == caught.size == 0


def test_dead_critters_are_not_caught():
    alive = np.array([False, True])
    foxes, caught = catch(points((1000, 600)), points((1005, 600), (1020, 600)), alive, REACH)
    assert (foxes.tolist(), caught.tolist()) == ([0], [1])


def test_two_critters_within_reach():
    alive = np.array([True, True])
    foxes, caught = catch(points((1000, 600)), points((1020, 600), (1010, 600)), alive, REACH)
    assert (foxes.tolist(), caught.tolist()) == ([0], [1])


def test_two_foxes_one_critter():
    foxes = foxes_for(FarmConfig(foxes=FoxConfig(count=2, speed=5.0)))
    foxes.inside[:] = True
    foxes.pos[:] = [(980, 600), (1030, 600)]  # after one 5-unit step: 15 and 25 units away
    caught = foxes.hunt(AFTER_GRACE, points((1000, 600)), np.array([True]), 14.0)
    assert caught.tolist() == [0]
    assert foxes.pos.tolist() == [[985.0, 600.0], [1025.0, 600.0]]
    assert foxes.rest.tolist() == [30, 0]  # the fox that lost the critter does not rest


def test_foxes_do_nothing_during_the_grace_period():
    foxes = foxes_for()
    foxes.inside[:] = True
    foxes.pos[0] = (1000, 600)
    before = foxes.pos.copy()
    caught = foxes.hunt(90, points((1010, 600)), np.array([True]), 14.0)
    assert caught.size == 0
    assert np.array_equal(foxes.pos, before)


@pytest.mark.parametrize("count", [1, 4, 6])
def test_hunting_keeps_the_arrays_aligned(count):
    foxes = foxes_for(FarmConfig(foxes=FoxConfig(count=count)))
    foxes.hunt(AFTER_GRACE, points((1000, 600)), np.array([True]), 14.0)
    assert foxes.pos.shape == (count, 2)
    assert foxes.inside.shape == foxes.rest.shape == (count,)


# --- 3.4 foxes in the tick ---


def default_world(seed: int = 0) -> World:
    config = FarmConfig()
    return World(config, seed=seed, genomes=random_population(config, seed))


def test_grace_period():
    world = default_world()
    for _ in range(90):
        world.step()
    assert world.foxes.pos.tolist() == OPENINGS
    assert not np.any(world.critters.death_cause == DeathCause.CAUGHT)


def test_end_of_the_grace_period():
    world = default_world()
    for _ in range(91):
        world.step()
    openings, entries = np.array(OPENINGS, float), np.array(ENTRIES, float)
    inward = (entries - openings) / np.linalg.norm(entries - openings, axis=1)[:, None]
    assert world.foxes.pos == pytest.approx(openings + 4.5 * inward)


def test_walking_in():
    world = default_world()
    for _ in range(104):
        world.step()
    assert not world.foxes.inside[0]
    world.step()
    assert world.tick == 105
    assert world.foxes.pos[0].tolist() == [70.0, 70.0]
    assert world.foxes.inside[0]


STILL = (1600, 300, EAST), (1600, 900, EAST)
"""A rabbit and a mouse far from everything, for tests about the bird."""


def hunting_world(critters, foxes) -> World:
    """Critters that stand still where the test says, and foxes already inside, hunting
    from tick 1. Critters are (x, y, heading) per row: bird, rabbit, mouse."""
    config = FarmConfig(
        critters=CritterConfig(per_species=1),
        apples=NO_APPLES,
        foxes=FoxConfig(count=len(foxes), grace_s=0.0),
        round=RoundConfig(end_alive=0),
    )
    world = placed_world(config, constant_genomes(config, throttle=-SATURATED), critters)
    world.foxes.pos[:] = foxes
    world.foxes.inside[:] = True
    return world


def test_cornering_a_critter():
    world = hunting_world([(64, 600, EAST), *STILL], [(200, 600)])
    while world.critters.alive[0]:
        world.step()
    record = world.critters.record(0)
    assert record.death_cause is DeathCause.CAUGHT
    assert record.death_tick == world.tick == 23
    assert world.foxes.pos[0].tolist() == [96.5, 600.0]
    assert world.critters.pos[0].tolist() == [64.0, 600.0]


def resting_world() -> World:
    # Tick 1: the fox steps to (1004.5, 600) and catches the bird, 5.5 units away. The rabbit,
    # about 30.3 units away, is within reach too.
    return hunting_world([(1010, 600, EAST), (1000, 630, EAST), (1600, 900, EAST)], [(1000, 600)])


def test_a_second_critter_within_reach():
    world = resting_world()
    world.step()
    assert world.critters.record(0).death_cause is DeathCause.CAUGHT
    assert world.critters.alive[1]
    for _ in range(30):
        world.step()
    assert world.tick == 31
    assert world.critters.alive[1]  # still alive at t + 30
    world.step()
    assert world.critters.record(1).death_tick == 32  # caught at t + 31
    assert world.critters.record(1).death_cause is DeathCause.CAUGHT


def test_standing_still_while_resting():
    world = resting_world()
    world.step()
    fox, rabbit = world.foxes.pos[0].copy(), world.critters.pos[1].copy()
    for _ in range(30):
        world.step()
        assert np.array_equal(world.foxes.pos[0], fox)
        # The fox overlaps the rabbit, but foxes and critters do not push each other.
        assert np.array_equal(world.critters.pos[1], rabbit)


def test_caught_before_eating():
    world = hunting_world([(1020, 600, EAST), *STILL], [(1000, 600)])
    world.critters.energy[0] = world.critters.max_energy[0] / 2
    slot = put_apple(world, 1020, 600)
    world.step()
    record = world.critters.record(0)
    assert record.death_cause is DeathCause.CAUGHT
    assert record.apples_eaten == 0
    assert world.apple_active[slot]


def test_caught_before_starving():
    world = hunting_world([(1020, 600, EAST), *STILL], [(1000, 600)])
    world.critters.energy[0] = 1.0  # one tick left
    world.step()
    record = world.critters.record(0)
    assert record.death_tick == 1
    assert record.death_cause is DeathCause.CAUGHT


def resting_foxes(*positions) -> Foxes:
    """Foxes inside that rest during the next hunt: only the push moves them."""
    foxes = foxes_for(FarmConfig(foxes=FoxConfig(count=len(positions))))
    foxes.pos[:] = positions
    foxes.inside[:] = True
    foxes.rest[:] = 5
    return foxes


def test_pushed_against_the_fence():
    foxes = resting_foxes((70, 600), (80, 600))
    foxes.hunt(AFTER_GRACE, points((1000, 300)), np.array([True]), 14.0)
    assert foxes.pos.tolist() == [[70.0, 600.0], [95.0, 600.0]]


def test_two_overlapping_foxes():
    foxes = resting_foxes((1000, 600), (1030, 600))
    foxes.hunt(AFTER_GRACE, points((1000, 300)), np.array([True]), 14.0)
    assert foxes.pos.tolist() == [[995.0, 600.0], [1035.0, 600.0]]


def test_foxes_outside_do_not_push():
    foxes = resting_foxes((25, 25), (25, 25))
    foxes.inside[:] = False
    foxes.hunt(AFTER_GRACE, points((1000, 300)), np.array([True]), 14.0)
    assert foxes.pos.tolist() == [[25.0, 25.0], [25.0, 25.0]]


def test_chasing_the_same_critter():
    foxes = foxes_for(FarmConfig(foxes=FoxConfig(count=2)))
    foxes.pos[:] = (500, 600)
    foxes.inside[:] = True
    critter = points((500, 1100))
    for _ in range(60):
        foxes.hunt(AFTER_GRACE, critter, np.array([True]), 14.0)
        apart = np.linalg.norm(foxes.pos[0] - foxes.pos[1])
        assert apart >= 39


# --- S6: the turn limit ---


def test_no_turn_limit_by_default():
    assert FoxConfig().max_turn is None
    assert foxes_for().max_turn is None


def test_heading_starts_along_the_walk_in():
    foxes = foxes_for()
    expected = [np.pi / 4, 3 * np.pi / 4, -np.pi / 4, -3 * np.pi / 4]
    assert foxes.heading == pytest.approx(expected)


def test_turning_toward_a_critter_behind():
    pos, heading = chase_turning(points((1000, 600)), np.array([0.0]), points((900, 650)),
                                 np.array([True]), 4.5, 0.1, LOW, HIGH)  # fmt: skip
    assert heading == pytest.approx([0.1])
    assert pos[0] == pytest.approx([1000 + 4.5 * np.cos(0.1), 600 + 4.5 * np.sin(0.1)])


def test_turning_the_short_way():
    _, left = chase_turning(points((1000, 600)), np.array([0.0]), points((900, 550)),
                            np.array([True]), 4.5, 0.1, LOW, HIGH)  # fmt: skip
    assert left == pytest.approx([-0.1])


def test_a_target_within_the_limit_is_faced_exactly():
    target = (1100, 605)
    wanted = np.arctan2(5, 100)
    pos, heading = chase_turning(points((1000, 600)), np.array([0.0]), points(target),
                                 np.array([True]), 4.5, 0.1, LOW, HIGH)  # fmt: skip
    assert heading == pytest.approx([wanted])
    assert pos[0] == pytest.approx([1000 + 4.5 * np.cos(wanted), 600 + 4.5 * np.sin(wanted)])


def test_a_turning_fox_with_no_critters_left_stands_still():
    pos, heading = chase_turning(points((1000, 600)), np.array([1.0]), points((900, 650)),
                                 np.array([False]), 4.5, 0.1, LOW, HIGH)  # fmt: skip
    assert pos.tolist() == [[1000.0, 600.0]] and heading.tolist() == [1.0]


def test_a_turning_fox_stays_inside_the_fence():
    pos, _ = chase_turning(points((72, 600)), np.array([np.pi]), points((300, 600)),
                           np.array([True]), 4.5, 0.1, LOW, HIGH)  # fmt: skip
    assert pos[0][0] == 70.0


def test_foxes_in_a_world_with_a_turn_limit():
    config = FarmConfig(foxes=FoxConfig(speed=4.5, max_turn=0.05))
    world = World(config, 0, random_population(config, 0))
    for _ in range(200):
        world.step()
    foxes = world.foxes
    assert foxes.inside.all()
    checked = 0
    for _ in range(100):
        before_pos, before_heading = foxes.pos.copy(), foxes.heading.copy()
        chasing = foxes.rest == 0
        world.step()
        moved = chasing & (foxes.rest == 0)
        turn = (foxes.heading - before_heading + np.pi) % (2 * np.pi) - np.pi
        assert np.all(np.abs(turn[moved]) <= 0.05 + 1e-12)
        # Away from the fence and from other foxes (which push each other apart), a chasing
        # fox moves exactly its speed along its new heading.
        gaps = np.hypot(*(foxes.pos[:, None] - foxes.pos[None, :]).transpose(2, 0, 1))
        alone = (gaps + np.eye(len(gaps)) * 1e9).min(axis=1) > 2 * foxes.radius + 10
        away = np.all((foxes.pos > LOW + 10) & (foxes.pos < HIGH - 10), axis=1)
        free = moved & alone & away
        step = foxes.pos[free] - before_pos[free]
        along = 4.5 * np.stack([np.cos(foxes.heading[free]), np.sin(foxes.heading[free])], 1)
        assert step == pytest.approx(along)
        checked += int(free.sum())
    assert checked > 100


# --- new foxes ---

NEW_FOX = 90 + 600
"""The tick the first new fox arrives by default: 20 s after the end of the grace period."""


def hunt_until(foxes: Foxes, last: int, start: int = AFTER_GRACE) -> None:
    """Hunt every tick from `start` to `last` with one dead critter, so no fox chases."""
    for tick in range(start, last + 1):
        foxes.hunt(tick, points((1000, 600)), np.array([False]), 14.0)


def test_the_first_new_fox():
    foxes = foxes_for()
    hunt_until(foxes, NEW_FOX - 1)
    assert foxes.count == 4
    hunt_until(foxes, NEW_FOX, start=NEW_FOX)
    assert foxes.count == 5
    assert foxes.pos[4].tolist() == OPENINGS[0]
    assert foxes.entry[4].tolist() == ENTRIES[0]
    assert not foxes.inside[4] and foxes.rest[4] == 0
    assert foxes.heading[4] == pytest.approx(np.pi / 4)


def test_new_foxes_take_the_openings_in_turn():
    foxes = foxes_for()
    hunt_until(foxes, 90 + 5 * 600)
    assert foxes.count == 9
    assert foxes.entry[4:].tolist() == ENTRIES + [ENTRIES[0]]
    assert foxes.pos[8].tolist() == OPENINGS[0]
    assert foxes.inside[:8].all() and not foxes.inside[8]
    assert foxes.inside.shape == foxes.rest.shape == foxes.heading.shape == (9,)


def test_a_new_fox_walks_in_from_the_next_tick():
    foxes = foxes_for()
    hunt_until(foxes, NEW_FOX + 1)
    step = 4.5 / np.sqrt(2)
    assert foxes.pos[4] == pytest.approx([25 + step, 25 + step])


def test_no_new_foxes():
    foxes = foxes_for(FarmConfig(foxes=FoxConfig(new_fox_every_s=None)))
    hunt_until(foxes, 90 + 3 * 600)
    assert foxes.count == 4


def test_no_foxes_means_no_new_foxes():
    foxes = foxes_for(FarmConfig(foxes=FoxConfig(count=0)))
    hunt_until(foxes, 90 + 3 * 600)
    assert foxes.count == 0


def test_new_foxes_in_a_round():
    world = default_world()
    counts = {}
    while not world.round_over:
        world.step()
        counts[world.tick] = world.foxes.count
    assert world.end_tick > NEW_FOX
    assert counts[NEW_FOX - 1] == 4 and counts[NEW_FOX] == 5
    assert world.foxes.count == 4 + (world.end_tick - 90) // 600
