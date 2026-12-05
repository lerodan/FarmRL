import math

import numpy as np
import pytest

from farm.config import FarmConfig, FoxConfig
from farm.sim.critters import random_population
from farm.sim.layout import Rect
from farm.sim.senses import (
    APPLE,
    ENERGY,
    FENCE,
    FOX_1,
    FOX_2,
    INPUT_NAMES,
    NEIGHBOR,
    SENSOR_COUNT,
    TARGET_KINDS,
    encode_targets,
    find_targets,
    sense,
)
from farm.sim.world import World

D = math.hypot(2150, 1200)
INTERIOR = Rect(50, 50, 2100, 1150)
EAST, SOUTH = 0.0, math.pi / 2


def inputs(critters, apples=(), foxes=(), alive=None, energy=None) -> np.ndarray:
    """Sense hand-placed critters, given as (x, y, heading) tuples."""
    critters = np.array(critters, dtype=float)
    n = len(critters)
    return sense(
        critters[:, :2],
        critters[:, 2],
        np.ones(n, dtype=bool) if alive is None else np.array(alive),
        np.ones(n) if energy is None else np.array(energy, dtype=float),
        np.array(apples, dtype=float).reshape(-1, 2),
        np.array(foxes, dtype=float).reshape(-1, 2),
        INTERIOR,
        D,
    )


def approx(*values):
    return pytest.approx(values, abs=1e-6)


# --- sixteen inputs in a fixed order ---


def test_input_vector():
    config = FarmConfig()
    world = World(config, seed=0, genomes=random_population(config, 0))
    x = world.sense()
    assert x.shape == (120, SENSOR_COUNT) == (120, 16)
    assert x.dtype == np.float32
    assert len(INPUT_NAMES) == 16
    assert INPUT_NAMES[ENERGY] == "energy"
    assert [INPUT_NAMES[s.start] for s in (APPLE, FOX_1, FOX_2, FENCE, NEIGHBOR)] == [
        "apple sin",
        "fox 1 sin",
        "fox 2 sin",
        "fence sin",
        "critter sin",
    ]


# --- egocentric target encoding ---


def test_apple_straight_ahead():
    x = inputs([(1000, 600, EAST)], apples=[(1100, 600)])
    assert x[0, APPLE] == approx(0, 1, 1 - 100 / D)


def test_apple_to_the_left():
    x = inputs([(1000, 600, EAST)], apples=[(1000, 500)])
    assert x[0, APPLE] == approx(-1, 0, 1 - 100 / D)


def test_apple_to_the_right():
    x = inputs([(1000, 600, EAST)], apples=[(1000, 700)])
    assert x[0, APPLE] == approx(1, 0, 1 - 100 / D)


def test_apple_behind():
    x = inputs([(1000, 600, EAST)], apples=[(900, 600)])
    assert x[0, APPLE] == approx(0, -1, 1 - 100 / D)


def test_same_view_anywhere_on_the_farm():
    x = inputs([(300, 300, SOUTH)], apples=[(300, 400)])
    assert x[0, APPLE] == approx(0, 1, 1 - 100 / D)


# --- absent targets ---


def test_no_apples_on_the_field():
    x = inputs([(1000, 600, EAST)], apples=[])
    assert x[0, APPLE] == approx(0, 0, 0)


def test_last_critter_alive():
    x = inputs([(1000, 600, EAST), (1050, 600, EAST)], alive=[True, False])
    assert x[0, NEIGHBOR] == approx(0, 0, 0)
    alone = inputs([(1000, 600, EAST)])
    assert alone[0, NEIGHBOR] == approx(0, 0, 0)


# --- nearest apple ---


def test_nearest_of_two_apples():
    x = inputs([(1000, 600, EAST)], apples=[(1000, 400), (1050, 600)])
    assert x[0, APPLE] == approx(0, 1, 1 - 50 / D)


# --- fox inputs ---


def test_farm_without_foxes():
    config = FarmConfig(foxes=FoxConfig(count=0))
    world = World(config, seed=0, genomes=random_population(config, 0))
    assert not world.sense()[:, 3:9].any()


def test_two_nearest_foxes():
    x = inputs([(1000, 600, EAST)], foxes=[(1000, 900), (1100, 600), (1000, 400)])
    assert x[0, FOX_1] == approx(0, 1, 1 - 100 / D)
    assert x[0, FOX_2] == approx(-1, 0, 1 - 200 / D)


def test_two_nearest_of_four_foxes():
    foxes = [(1100, 600), (1000, 400), (1600, 600), (300, 600)]
    x = inputs([(1000, 600, EAST)], foxes=foxes)
    assert x[0, FOX_1] == approx(0, 1, 1 - 100 / D)
    assert x[0, FOX_2] == approx(-1, 0, 1 - 200 / D)


def test_before_the_first_fox():
    config = FarmConfig()
    world = World(config, seed=0, genomes=random_population(config, 0))
    assert world.foxes.count == 0  # no fox comes in through the gate before tick 90
    assert not world.sense()[:, 3:9].any()


def test_foxes_waiting_in_the_openings():
    config = FarmConfig(foxes=FoxConfig(entry="corners"))
    world = World(config, seed=0, genomes=random_population(config, 0))
    x = world.sense()
    openings = np.array(world.layout.openings)
    pos = world.critters.pos
    dist = np.linalg.norm(pos[:, None, :] - openings[None, :, :], axis=2)
    nearest = np.sort(dist, axis=1)[:, :2]
    assert x[:, FOX_1][:, 2] == pytest.approx(1 - nearest[:, 0] / D, abs=1e-6)
    assert x[:, FOX_2][:, 2] == pytest.approx(1 - nearest[:, 1] / D, abs=1e-6)
    assert np.all(x[:, FOX_1][:, 2] > 0) and np.all(x[:, FOX_2][:, 2] > 0)


def test_a_single_fox():
    config = FarmConfig(foxes=FoxConfig(count=1))
    world = World(config, seed=0, genomes=random_population(config, 0))
    while world.tick < 90:
        world.step()
    assert world.foxes.pos.tolist() == [[1075.0, 1175.0]]  # standing in the gate
    x = world.sense()
    alive = world.critters.alive
    dist = np.linalg.norm(world.critters.pos - np.array([1075.0, 1175.0]), axis=1)
    assert x[alive][:, FOX_1][:, 2] == pytest.approx(1 - dist[alive] / D, abs=1e-6)
    assert not x[:, FOX_2].any()


def test_one_fox_leaves_the_second_sensor_empty():
    x = inputs([(1000, 600, EAST)], foxes=[(1100, 600)])
    assert x[0, FOX_1] == approx(0, 1, 1 - 100 / D)
    assert x[0, FOX_2] == approx(0, 0, 0)


# --- nearest point on the fence ---


def test_near_the_left_fence():
    x = inputs([(100, 600, EAST)])
    assert x[0, FENCE] == approx(0, -1, 1 - 50 / D)


def test_near_the_top_fence():
    x = inputs([(1000, 80, EAST)])
    assert x[0, FENCE] == approx(-1, 0, 1 - 30 / D)


def test_near_the_right_and_bottom_fence():
    right = inputs([(2060, 600, EAST)])
    assert right[0, FENCE] == approx(0, 1, 1 - 40 / D)
    bottom = inputs([(1000, 1130, EAST)])
    assert bottom[0, FENCE] == approx(1, 0, 1 - 20 / D)


def test_in_front_of_the_gate():
    # The gate is an opening, but critters cannot leave the area inside the fence, so the
    # gate counts as fence.
    config = FarmConfig()
    world = World(config, seed=0, genomes=random_population(config, 0))
    world.critters.pos[0] = (1075, 1100)
    world.critters.heading[0] = EAST
    assert world.layout.gate is not None
    assert world.sense()[0, FENCE] == approx(1, 0, 1 - 50 / D)
    assert world.sensed_targets(0)["fence"] == pytest.approx((1075, 1150))


# --- nearest other critter ---


def test_nearest_neighbor_of_another_species():
    # Rows: a bird, a mouse, another bird. Species do not matter to the sensor.
    x = inputs([(1000, 600, EAST), (1040, 600, EAST), (1000, 700, EAST)])
    assert x[0, NEIGHBOR] == approx(0, 1, 1 - 40 / D)


def test_dead_critters_are_not_sensed():
    x = inputs([(1000, 600, EAST), (1030, 600, EAST), (1000, 680, EAST)], alive=[True, False, True])
    assert x[0, NEIGHBOR] == approx(1, 0, 1 - 80 / D)


def test_rows_of_dead_critters_are_zero():
    x = inputs([(1000, 600, EAST), (1100, 600, EAST)], apples=[(900, 600)], alive=[True, False])
    assert not x[1].any()


# --- energy input ---


def test_full_reserve():
    config = FarmConfig()
    world = World(config, seed=0, genomes=random_population(config, 0))
    assert np.all(world.sense()[:, ENERGY] == 1)


def test_partly_empty():
    config = FarmConfig()
    world = World(config, seed=0, genomes=random_population(config, 0))
    rabbit = 40  # rows 40..79 are rabbits
    world.critters.energy[rabbit] = 5 * 30  # 5 s of a 20 s maximum
    assert world.sense()[rabbit, ENERGY] == pytest.approx(0.25)


# --- sensed targets ---


def test_points_of_a_hand_placed_scene():
    pos = np.array([(1000.0, 700.0), (1000.0, 750.0)])
    targets = find_targets(
        pos,
        np.ones(2, dtype=bool),
        np.array([(1100.0, 700.0), (1000.0, 300.0)]),
        np.array([(1000.0, 500.0), (1600.0, 700.0), (300.0, 700.0)]),
        INTERIOR,
    )
    assert targets.points(pos, 0) == {
        "apple": (1100, 700),
        "fox_1": (1000, 500),
        "fox_2": (1600, 700),
        "fence": (1000, 1150),
        "neighbor": (1000, 750),
    }


def test_absent_targets_have_no_point():
    pos = np.array([(1000.0, 700.0), (1040.0, 700.0)])
    targets = find_targets(
        pos, np.array([True, False]), np.empty((0, 2)), np.array([(1000.0, 500.0)]), INTERIOR
    )
    points = targets.points(pos, 0)
    assert points["apple"] is None
    assert points["neighbor"] is None
    assert points["fox_1"] == (1000, 500)
    assert points["fox_2"] is None
    assert points["fence"] == (1000, 1150)


def test_targets_match_the_inputs():
    config = FarmConfig()
    world = World(config, seed=2, genomes=random_population(config, 2))
    for _ in range(300):
        world.step()
    c = world.critters
    assert np.count_nonzero(c.alive) > 0
    encoded = encode_targets(world.find_targets(), c.heading, world.diagonal)
    sensed = world.sense()
    rows = np.flatnonzero(c.alive)
    assert np.array_equal(encoded[rows].astype(np.float32), sensed[rows, :ENERGY])

    # The points re-encode to the same inputs: the lines the viewer draws are what is sensed.
    for row in rows:
        points = world.sensed_targets(int(row))
        for kind, sensor in zip(TARGET_KINDS, (APPLE, FOX_1, FOX_2, FENCE, NEIGHBOR), strict=True):
            point = points[kind]
            if point is None:
                assert not sensed[row, sensor].any()
                continue
            dx, dy = point[0] - c.pos[row, 0], point[1] - c.pos[row, 1]
            dist = math.hypot(dx, dy)
            h = c.heading[row]
            expected = (
                (-dx * math.sin(h) + dy * math.cos(h)) / dist if dist else 0.0,
                (dx * math.cos(h) + dy * math.sin(h)) / dist if dist else 0.0,
                1 - dist / world.diagonal,
            )
            assert sensed[row, sensor] == pytest.approx(expected, abs=1e-5)
