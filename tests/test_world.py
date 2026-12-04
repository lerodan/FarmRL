import time

import numpy as np
import pytest

from farm.config import AppleConfig, FarmConfig
from farm.neuro.brain import forward
from farm.sim.critters import random_population
from farm.sim.round import Outcome, play_round
from farm.sim.world import World


def make_world(seed: int = 0, **apples) -> World:
    config = FarmConfig(apples=AppleConfig(**apples)) if apples else FarmConfig()
    return World(config, seed=seed)


def step(world: World, ticks: int) -> World:
    for _ in range(ticks):
        world.step()
    return world


def same_state(a: World, b: World) -> bool:
    return (
        a.tick == b.tick
        and np.array_equal(a.apple_active, b.apple_active)
        and np.array_equal(a.apple_pos, b.apple_pos)
    )


# --- simulation-core: fixed time step ---


def test_one_simulated_second_is_30_ticks():
    world = step(make_world(), 30)
    assert world.tick == 30
    assert world.seconds == pytest.approx(1.0)


def test_wall_clock_time_has_no_effect():
    fast = step(make_world(seed=3), 60)
    slow = make_world(seed=3)
    for _ in range(60):
        slow.step()
        time.sleep(0.001)
    assert same_state(fast, slow)


# --- apple-supply ---


def test_initial_count():
    world = make_world()
    assert world.tick == 0
    assert world.apple_count == 70


def test_apples_stay_inside_the_fence():
    world = make_world(seed=11)
    for _ in range(300):
        world.step()
        pos = world.apple_positions()
        assert np.all((pos[:, 0] >= 60) & (pos[:, 0] <= 2090))
        assert np.all((pos[:, 1] >= 60) & (pos[:, 1] <= 1140))


def test_no_spawn_between_spawn_ticks():
    world = make_world(spawn_interval_ticks=4)
    assert step(world, 3).apple_count == 70
    assert step(world, 1).apple_count == 71


def test_spawn_schedule():
    world = make_world()
    step(world, 1)
    assert world.apple_count == 71
    step(world, 59)
    assert world.apple_count == 130


def test_reaching_the_cap():
    assert step(make_world(), 300).apple_count == 200


def test_removal_frees_room():
    world = step(make_world(), 130)
    assert world.apple_count == 200
    world.remove_apples(np.flatnonzero(world.apple_active)[:3])
    assert world.apple_count == 197
    step(world, 1)  # tick 131 is the next spawn tick
    assert world.apple_count == 198


def test_skipped_spawns_are_not_queued():
    world = step(make_world(), 300)  # full since tick 130: 170 spawns skipped
    world.remove_apples(np.flatnonzero(world.apple_active)[:1])
    step(world, 1)
    assert world.apple_count == 200
    world.remove_apples(np.flatnonzero(world.apple_active)[:5])
    step(world, 1)
    assert world.apple_count == 196


def test_apples_may_appear_in_the_courtyard():
    world = step(make_world(seed=5), 300)
    court = world.layout.courtyard
    pos = world.apple_positions()
    in_court = (
        (pos[:, 0] > court.left)
        & (pos[:, 0] < court.right)
        & (pos[:, 1] > court.top)
        & (pos[:, 1] < court.bottom)
    )
    # 200 uniform apples, courtyard is ~10% of the area: at least one lands there.
    assert in_court.any()


# --- simulation-core: determinism and configuration ---


def test_same_seed_same_round():
    a, b = make_world(seed=42), make_world(seed=42)
    for _ in range(300):
        a.step()
        b.step()
        assert same_state(a, b)


def test_different_seeds_different_rounds():
    a, b = make_world(seed=1), make_world(seed=2)
    assert not np.array_equal(a.apple_positions(), b.apple_positions())


def test_overriding_the_apple_cap():
    world = make_world(initial_count=5, max_count=10)
    for _ in range(300):
        world.step()
        assert world.apple_count <= 10
    assert world.apple_count == 10


def same_critters(a: World, b: World) -> bool:
    ca, cb = a.critters, b.critters
    return all(
        np.array_equal(getattr(ca, name), getattr(cb, name))
        for name in (
            "pos",
            "heading",
            "energy",
            "alive",
            "apples_eaten",
            "death_tick",
            "death_cause",
        )
    )


def test_same_seed_same_round_with_critters():
    config = FarmConfig()
    genomes = random_population(config, 0)
    a, b = World(config, seed=42, genomes=genomes), World(config, seed=42, genomes=genomes)
    for _ in range(300):
        a.step()
        b.step()
        assert same_state(a, b)
        assert same_critters(a, b)
        assert same_foxes(a, b)
    assert a.critters.apples_eaten.sum() > 0, "the round should include some eating"
    assert not a.critters.alive.all(), "the round should include some deaths"
    assert a.foxes.inside.all(), "the foxes should have come in"


def same_foxes(a: World, b: World) -> bool:
    fa, fb = a.foxes, b.foxes
    return all(
        np.array_equal(getattr(fa, name), getattr(fb, name)) for name in ("pos", "inside", "rest")
    )


def test_same_seed_same_results():
    config = FarmConfig()
    genomes = random_population(config, 5)
    a = play_round(config, seed=5, genomes=genomes)
    b = play_round(config, seed=5, genomes=genomes)
    assert (a.end_tick, a.end_reason) == (b.end_tick, b.end_reason)
    for name in ("species", "ticks_alive", "apples_eaten", "outcome"):
        assert np.array_equal(getattr(a, name), getattr(b, name))
    assert np.any(a.outcome == Outcome.CAUGHT), "the round should include some catches"


# --- brain-view: live activations ---


def living_world(ticks: int) -> World:
    config = FarmConfig()
    world = World(config, seed=4, genomes=random_population(config, 4))
    return step(world, ticks)


@pytest.mark.parametrize("ticks", [0, 200])
def test_brain_activity_is_what_the_critter_senses(ticks):
    world = living_world(ticks)
    senses = world.sense()
    outputs = forward(world.critters.weights, senses)
    for row in np.flatnonzero(world.critters.alive)[::7]:
        activity = world.brain_activity(row)
        assert np.array_equal(activity.inputs, senses[row])
        assert activity.hidden.shape == (16,)
        assert np.all(np.abs(activity.hidden) <= 1)
        assert np.array_equal(activity.outputs, outputs[row])


@pytest.mark.parametrize("ticks", [0, 200])
def test_the_critter_acts_on_the_outputs_shown(ticks):
    world = living_world(ticks)
    c = world.critters
    rows = np.flatnonzero(c.alive)[::7]
    before = c.heading.copy()
    turns = {row: float(world.brain_activity(row).outputs[0]) for row in rows}

    world.step()

    for row in rows:
        expected = before[row] + turns[row] * c.max_turn
        expected = (expected + np.pi) % (2 * np.pi) - np.pi
        assert c.heading[row] == pytest.approx(expected, abs=1e-6)
