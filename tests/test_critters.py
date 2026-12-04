import math

import numpy as np
import pytest

from farm.config import AppleConfig, CritterConfig, FarmConfig, FoxConfig, RoundConfig
from farm.sim.critters import (
    DeathCause,
    architecture,
    eat,
    nearest_pairs,
    push_apart,
    random_population,
)
from farm.sim.senses import NEIGHBOR
from farm.sim.world import World

D = math.hypot(2150, 1200)
EAST, WEST = 0.0, math.pi
SATURATED = 20.0
"""An output bias whose tanh is exactly 1 in float32."""

# A farm where apples appear only when a test puts them there.
NO_APPLES = AppleConfig(initial_count=0, spawn_interval_ticks=10**6, max_count=5)

# The S2 farm: no foxes, and a round that goes on until every critter is dead.
NO_FOXES = FoxConfig(count=0)
UNTIL_ALL_DEAD = RoundConfig(end_alive=0)


def small_config(per_species: int = 1, apples: AppleConfig = NO_APPLES) -> FarmConfig:
    return FarmConfig(
        critters=CritterConfig(per_species=per_species),
        apples=apples,
        foxes=NO_FOXES,
        round=UNTIL_ALL_DEAD,
    )


def constant_genomes(config: FarmConfig, turn: float = 0.0, throttle: float = 0.0) -> dict:
    """Genomes whose outputs are always tanh(turn) and tanh(throttle): only the biases are set."""
    size = architecture(config).genome_size
    genome = np.zeros((config.critters.per_species, size), dtype=np.float32)
    genome[:, size - 2] = turn
    genome[:, size - 1] = throttle
    return {name: genome.copy() for name in config.critters.names}


def placed_world(config: FarmConfig, genomes: dict, placements) -> World:
    """A world whose critters stand where the test says: (x, y, heading) per row."""
    world = World(config, seed=0, genomes=genomes)
    for row, (x, y, heading) in enumerate(placements):
        world.critters.pos[row] = (x, y)
        world.critters.heading[row] = heading
    return world


def put_apple(world: World, x: float, y: float) -> int:
    slot = int(np.flatnonzero(~world.apple_active)[0])
    world.apple_pos[slot] = (x, y)
    world.apple_active[slot] = True
    return slot


FAR_APART = [(1000, 600, EAST), (400, 300, EAST), (1600, 900, EAST)]
"""Bird, rabbit and mouse, far from each other and from the fence."""


# --- 3.1 one critter per genome ---


def test_full_population():
    config = FarmConfig()
    world = World(config, seed=0, genomes=random_population(config, 0))
    critters = world.critters
    assert critters.count == 120
    assert critters.alive_by_species() == [("bird", 40), ("rabbit", 40), ("mouse", 40)]
    assert list(critters.species[:40]) == [0] * 40
    assert list(critters.species[80:]) == [2] * 40


def test_rows_follow_the_genomes():
    config = FarmConfig()
    genomes = random_population(config, 0)
    world = World(config, seed=0, genomes=genomes)
    assert np.array_equal(world.critters.genomes[40:80], genomes["rabbit"])


def test_wrong_number_of_genomes():
    config = FarmConfig()
    genomes = random_population(config, 0)
    genomes["rabbit"] = genomes["rabbit"][:39]
    with pytest.raises(ValueError, match=r"genomes\[rabbit\].*expected 40 genomes"):
        World(config, seed=0, genomes=genomes)


def test_missing_species():
    config = FarmConfig()
    genomes = random_population(config, 0)
    del genomes["mouse"]
    with pytest.raises(ValueError, match="mouse"):
        World(config, seed=0, genomes=genomes)


def test_no_genomes():
    world = World(FarmConfig(), seed=0)
    assert world.critters is None
    for _ in range(60):
        world.step()
    assert world.apple_count == 130


# --- 3.1 spawning in the courtyard ---


@pytest.fixture(scope="module")
def spawned() -> World:
    config = FarmConfig()
    return World(config, seed=3, genomes=random_population(config, 3))


def test_spawn_area(spawned):
    pos = spawned.critters.pos
    assert np.all((pos[:, 0] >= 814) & (pos[:, 0] <= 1336))
    assert np.all((pos[:, 1] >= 414) & (pos[:, 1] <= 786))
    gaps = np.hypot(*(pos[:, None, :] - pos[None, :, :]).transpose(2, 0, 1))
    np.fill_diagonal(gaps, np.inf)
    assert gaps.min() >= 28


def test_spawn_full_energy_random_headings(spawned):
    critters = spawned.critters
    assert np.array_equal(critters.energy, critters.max_energy)
    assert np.all((critters.heading >= -math.pi) & (critters.heading < math.pi))
    assert np.unique(critters.heading).size == 120


def test_species_are_mixed(spawned):
    center = (800 + 1350) / 2
    for species in range(3):
        x = spawned.critters.pos[spawned.critters.species == species, 0]
        assert (x < center).any() and (x > center).any()


def test_spawn_follows_the_seed():
    config = FarmConfig()
    genomes = random_population(config, 0)
    a, b, c = (World(config, seed=s, genomes=genomes).critters for s in (1, 1, 2))
    assert np.array_equal(a.pos, b.pos) and np.array_equal(a.heading, b.heading)
    assert not np.array_equal(a.pos, c.pos)
    assert not np.array_equal(a.heading, c.heading)


def test_critters_do_not_change_the_apples():
    config = FarmConfig()
    with_critters = World(config, seed=5, genomes=random_population(config, 5))
    without = World(config, seed=5)
    assert np.array_equal(with_critters.apple_active, without.apple_active)
    assert np.array_equal(with_critters.apple_pos, without.apple_pos)


def test_random_brains_follow_the_seed():
    config = FarmConfig()
    a, b, c = (
        random_population(config, 4),
        random_population(config, 4),
        random_population(config, 5),
    )
    assert all(np.array_equal(a[name], b[name]) for name in config.critters.names)
    assert not np.array_equal(a["bird"], c["bird"])
    assert a["bird"].shape == (40, 306)
    assert a["bird"].dtype == np.float32


# --- 3.3 movement from brain outputs ---


def test_outputs_of_zero():
    config = small_config()
    world = placed_world(config, constant_genomes(config), FAR_APART)
    world.step()
    bird = world.critters
    assert bird.heading[0] == EAST
    assert tuple(bird.pos[0]) == pytest.approx((1004.0, 600.0))


def test_full_turn():
    config = small_config()
    world = placed_world(config, constant_genomes(config, turn=SATURATED), FAR_APART)
    world.step()
    heading = world.critters.heading[0]
    assert heading == pytest.approx(0.2)
    expected = (1000 + 4 * math.cos(0.2), 600 + 4 * math.sin(0.2))
    assert tuple(world.critters.pos[0]) == pytest.approx(expected)


def test_speed_follows_the_species():
    config = small_config()
    world = placed_world(config, constant_genomes(config, throttle=SATURATED), FAR_APART)
    world.step()
    moved = world.critters.pos[:, 0] - np.array([x for x, _, _ in FAR_APART])
    assert moved == pytest.approx([8.0, 6.75, 6.25])


def test_driving_into_the_fence():
    config = small_config()
    placements = [(100, 600, WEST), (400, 300, EAST), (1600, 900, EAST)]
    world = placed_world(config, constant_genomes(config, throttle=SATURATED), placements)
    world.critters.heading[1:] = [math.pi / 2, math.pi / 2]  # rabbit and mouse go elsewhere
    for _ in range(30):
        world.step()
    assert world.critters.pos[0, 0] == 64
    assert world.critters.pos[0, 1] == pytest.approx(600)
    assert world.critters.heading[0] == pytest.approx(-math.pi)  # WEST, wrapped


def test_critters_stay_inside_the_fence():
    config = FarmConfig(apples=NO_APPLES, foxes=NO_FOXES, round=UNTIL_ALL_DEAD)
    world = World(config, seed=9, genomes=random_population(config, 9))
    for _ in range(600):
        world.step()
        pos = world.critters.pos
        assert np.all((pos[:, 0] >= 64) & (pos[:, 0] <= 2086))
        assert np.all((pos[:, 1] >= 64) & (pos[:, 1] <= 1136))


# --- 3.4 soft collision ---

LOW, HIGH = np.array([64.0, 64.0]), np.array([2086.0, 1136.0])


def test_two_overlapping_critters():
    pos = np.array([[1000.0, 600.0], [1020.0, 600.0]])
    push_apart(pos, np.array([True, True]), 14.0, LOW, HIGH)
    assert pos.tolist() == [[996.0, 600.0], [1024.0, 600.0]]


def test_critters_at_the_same_point():
    results = []
    for _ in range(2):
        pos = np.array([[1000.0, 600.0], [1000.0, 600.0]])
        push_apart(pos, np.array([True, True]), 14.0, LOW, HIGH)
        results.append(pos)
    assert results[0].tolist() == [[986.0, 600.0], [1014.0, 600.0]]
    assert np.array_equal(results[0], results[1])


@pytest.mark.parametrize("seed", range(5))
def test_a_crowd_spreads_out(seed):
    pos = np.random.default_rng(seed).uniform([1000, 550], [1100, 650], size=(20, 2))
    alive = np.ones(20, dtype=bool)
    for _ in range(30):
        push_apart(pos, alive, 14.0, LOW, HIGH)
    gaps = np.hypot(*(pos[:, None, :] - pos[None, :, :]).transpose(2, 0, 1))
    np.fill_diagonal(gaps, np.inf)
    assert 28 - gaps.min() <= 1


def test_dead_critters_do_not_block():
    pos = np.array([[1000.0, 600.0], [1010.0, 600.0]])
    push_apart(pos, np.array([True, False]), 14.0, LOW, HIGH)
    assert pos.tolist() == [[1000.0, 600.0], [1010.0, 600.0]]


def test_a_pushed_critter_stays_inside_the_fence():
    pos = np.array([[64.0, 600.0], [70.0, 600.0]])
    push_apart(pos, np.array([True, True]), 14.0, LOW, HIGH)
    assert pos[0, 0] == 64.0
    assert pos[1, 0] > 70.0


def test_species_collide_with_each_other():
    config = small_config()
    world = placed_world(
        config,
        constant_genomes(config, throttle=-SATURATED),  # nobody moves on their own
        [(1000, 600, EAST), (1010, 600, EAST), (1600, 900, EAST)],
    )
    world.step()
    gap = world.critters.pos[1, 0] - world.critters.pos[0, 0]
    assert gap == pytest.approx(28.0)


# --- 3.5 eating ---


def resolve_eating(energy_s, max_s, gain_s, critters, apples, alive=None):
    """Run the eating rule on hand-placed critters and apples. Energy in seconds."""
    n = len(critters)
    energy = np.array(energy_s, dtype=float) * 30
    eaten_count = np.zeros(n, dtype=np.int32)
    apple_pos = np.array(apples, dtype=float)
    apple_active = np.ones(len(apples), dtype=bool)
    eaten = eat(
        np.array(critters, dtype=float),
        np.ones(n, dtype=bool) if alive is None else np.array(alive),
        energy,
        np.full(n, max_s * 30.0),
        np.full(n, gain_s * 30.0),
        eaten_count,
        apple_pos,
        apple_active,
        reach=24.0,
    )
    return sorted(eaten.tolist()), energy / 30, eaten_count.tolist()


def test_touching_an_apple():
    eaten, energy, count = resolve_eating([10], 20, 8, [(1000, 600)], [(1020, 600)])
    assert eaten == [0]
    assert energy.tolist() == [18.0]
    assert count == [1]


def test_not_touching():
    eaten, energy, count = resolve_eating([10], 20, 8, [(1000, 600)], [(1025, 600)])
    assert eaten == []
    assert energy.tolist() == [10.0]
    assert count == [0]


def test_full_reserve():
    eaten, energy, count = resolve_eating([10], 10, 4, [(1000, 600)], [(1010, 600)])
    assert eaten == []
    assert count == [0]


def test_capped_gain():
    eaten, energy, _ = resolve_eating([30], 35, 15, [(1000, 600)], [(1010, 600)])
    assert eaten == [0]
    assert energy.tolist() == [35.0]


def test_two_critters_one_apple():
    eaten, energy, count = resolve_eating([5, 5], 20, 8, [(1000, 600), (1030, 600)], [(1010, 600)])
    assert eaten == [0]
    assert count == [1, 0]
    assert energy.tolist() == [13.0, 5.0]


def test_equal_distance_goes_to_the_first_row():
    eaten, _, count = resolve_eating([5, 5], 20, 8, [(990, 600), (1010, 600)], [(1000, 600)])
    assert eaten == [0]
    assert count == [1, 0]


def test_one_critter_two_apples():
    eaten, _, count = resolve_eating([5], 20, 8, [(1000, 600)], [(1015, 600), (1005, 600)])
    assert eaten == [1]
    assert count == [1]


def test_dead_critters_do_not_eat():
    eaten, _, count = resolve_eating([5], 20, 8, [(1000, 600)], [(1005, 600)], alive=[False])
    assert eaten == []
    assert count == [0]


def pairs(seekers, targets, reach=30.0):
    found = nearest_pairs(np.array(seekers, float), np.array(targets, float), reach)
    return [(int(s), int(t)) for s, t in zip(*found, strict=True)]


def test_nearest_pairs_two_seekers_one_target():
    assert pairs([(1000, 600), (1030, 600)], [(1010, 600)]) == [(0, 0)]
    assert pairs([(1030, 600), (1000, 600)], [(1010, 600)]) == [(1, 0)]


def test_nearest_pairs_one_seeker_two_targets():
    assert pairs([(1000, 600)], [(1015, 600), (1005, 600)]) == [(0, 1)]


def test_nearest_pairs_out_of_reach():
    assert pairs([(1000, 600)], [(1031, 600)]) == []
    assert pairs([], [(1000, 600)]) == []
    assert pairs([(1000, 600)], np.zeros((0, 2))) == []


def test_nearest_pairs_equal_distances_go_to_the_lower_seeker():
    assert pairs([(990, 600), (1010, 600)], [(1000, 600)]) == [(0, 0)]


def test_nearest_pairs_loser_gets_nothing():
    # Seeker 1 prefers target 0 (5 units) but seeker 0 is nearer to it (2 units), so seeker 1
    # gets nothing even though target 1 is within its reach.
    assert pairs([(998, 600), (1005, 600)], [(1000, 600), (1025, 600)]) == [(0, 0)]


def test_an_eaten_apple_leaves_the_field():
    config = small_config()
    world = placed_world(config, constant_genomes(config, throttle=-SATURATED), FAR_APART)
    world.step()  # nobody is hungry at tick 0; after one tick everyone is
    slot = put_apple(world, 1000, 610)
    world.step()
    assert not world.apple_active[slot]
    assert world.critters.apples_eaten.tolist() == [1, 0, 0]


# --- 3.6 energy, starvation and records ---


def test_starving_without_food():
    config = FarmConfig(apples=NO_APPLES, foxes=NO_FOXES, round=UNTIL_ALL_DEAD)
    world = World(config, seed=0, genomes=random_population(config, 0))
    for _ in range(1050):
        world.step()
    critters = world.critters
    assert not critters.alive.any()
    assert critters.death_tick.tolist() == [450] * 40 + [600] * 40 + [1050] * 40
    assert np.all(critters.death_cause == DeathCause.STARVED)


def test_eating_just_in_time():
    config = small_config()
    world = placed_world(config, constant_genomes(config, throttle=-SATURATED), FAR_APART)
    world.critters.energy[0] = 1.0  # one tick left
    put_apple(world, 1000, 600)
    world.step()
    record = world.critters.record(0)
    assert record.alive
    assert record.apples_eaten == 1
    assert world.critters.energy[0] == 1 + 180 - 1


def test_after_starving():
    config = small_config()
    genomes = constant_genomes(config, throttle=-SATURATED)  # rabbit and mouse stand still
    genomes["bird"][:, -2] = SATURATED  # the bird circles while it lives
    genomes["bird"][:, -1] = 0.0
    world = placed_world(config, genomes, [(1000, 680, EAST), (1000, 600, EAST), (1000, 750, EAST)])
    for _ in range(449):
        world.step()
    before = world.critters.pos[0].copy()
    world.step()
    assert world.critters.record(0).death_tick == 450
    assert not np.array_equal(world.critters.pos[0], before)  # it moved on its last tick
    where_it_died = world.critters.pos[0].copy()
    for _ in range(30):
        world.step()
    assert np.array_equal(world.critters.pos[0], where_it_died)
    rabbit = world.sense()[1]
    assert rabbit[NEIGHBOR][2] == pytest.approx(1 - 150 / D)  # the mouse, not the dead bird


def test_record_of_a_starved_critter():
    config = small_config()
    world = placed_world(config, constant_genomes(config, throttle=-SATURATED), FAR_APART)
    for tick in range(1, 901):
        if tick in (301, 451):
            put_apple(world, 1000, 600)
        world.step()
    record = world.critters.record(0)
    assert record.species == "bird"
    assert not record.alive
    assert record.apples_eaten == 2
    assert record.death_tick == 810
    assert record.death_cause is DeathCause.STARVED
    assert record.energy_s == 0.0


def test_record_of_a_caught_critter():
    config = small_config()
    world = placed_world(config, constant_genomes(config), FAR_APART)
    world.critters.apples_eaten[2] = 5
    world.critters.kill(np.array([2]), tick=700, cause=DeathCause.CAUGHT)
    record = world.critters.record(2)
    assert record.species == "mouse"
    assert not record.alive
    assert record.apples_eaten == 5
    assert record.death_tick == 700
    assert record.death_cause is DeathCause.CAUGHT


def test_record_of_a_living_critter():
    config = small_config()
    world = placed_world(config, constant_genomes(config), FAR_APART)
    world.step()
    record = world.critters.record(2)
    assert record.species == "mouse"
    assert record.alive
    assert record.death_tick is None
    assert record.death_cause is None
    assert record.energy_s == pytest.approx(35 - 1 / 30)
