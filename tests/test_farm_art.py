"""Slice S7a: the farm's art (lawn, dirt courtyard, wooden fence), the gate opening for each
fox, the shadows under the sprites and the HUD pill."""

import numpy as np
import pytest

from farm.config import AppleConfig, CritterConfig, FarmConfig, FoxConfig
from farm.sim.critters import random_population
from farm.sim.layout import FarmLayout
from farm.sim.world import World

CORNERS = [(25, 25), (2125, 25), (25, 1175), (2125, 1175)]
"""The centers of the four corner tiles."""
POST_TO_POST = 839 * 44 / 519
"""From one post's center to the other's in a fence segment 44 pixels tall."""


def pixels(surface) -> np.ndarray:
    import pygame

    return pygame.surfarray.array3d(surface).astype(int)


def config_with(entry: str = "gate", **foxes) -> FarmConfig:
    return FarmConfig(foxes=FoxConfig(entry=entry, **foxes))


@pytest.fixture(scope="module")
def assets(pygame_display):
    from farm.render.assets import load_assets

    return load_assets(FarmConfig())


@pytest.fixture(scope="module")
def renderer(pygame_display, assets):
    from farm.render.frame import FrameRenderer

    config = FarmConfig()
    return FrameRenderer(config, FarmLayout.from_config(config.world, "gate"), assets)


@pytest.fixture(scope="module")
def corners_renderer(pygame_display, assets):
    from farm.render.frame import FrameRenderer

    config = config_with("corners")
    return FrameRenderer(config, FarmLayout.from_config(config.world, "corners"), assets)


# --- 4.1 the art ---


def test_the_farm_art_is_cropped_and_scaled(assets, pygame_display):
    from farm.render.assets import TUFT_COLOR

    assert assets.fence.get_size() == (93, 44)
    assert assets.gate.get_size() == (150, 56)
    assert len(assets.tufts) == 6
    for tuft in assets.tufts:
        assert tuft.get_width() in (17, 21)
        alpha = pygame_display.surfarray.array_alpha(tuft)
        assert alpha.max() > 200 and alpha.min() == 0  # blades on a clear ground
        colors = pixels(tuft)[alpha > 0]
        assert np.abs(colors - TUFT_COLOR).max() <= 2  # one color, give or take the scaling


# --- 4.2 lawn and dirt ---


def test_smooth_noise():
    from farm.render.ground import smooth_noise

    a = smooth_noise((300, 200), 40, np.random.default_rng(3))
    assert a.shape == (300, 200)
    assert a.mean() == pytest.approx(0, abs=1e-9)
    assert a.std() == pytest.approx(1)
    assert np.array_equal(a, smooth_noise((300, 200), 40, np.random.default_rng(3)))
    assert np.abs(np.diff(a, axis=0)).mean() < 0.2  # smooth: neighbors are close


def test_lawn_and_dirt_from_a_seed(assets):
    from farm.render.ground import dirt, lawn

    def lawn_of(seed):
        return pixels(lawn((400, 300), np.random.default_rng(seed), assets.tufts))

    def dirt_of(seed):
        return pixels(dirt((300, 200), np.random.default_rng(seed)))

    assert np.array_equal(lawn_of(1), lawn_of(1))
    assert not np.array_equal(lawn_of(1), lawn_of(2))
    assert np.array_equal(dirt_of(1), dirt_of(1))
    assert not np.array_equal(dirt_of(1), dirt_of(2))


def test_lawn_is_green_and_dirt_is_brown(assets, pygame_display):
    from farm.render.ground import dirt, lawn

    grass = pixels(lawn((400, 300), np.random.default_rng(0), assets.tufts))
    assert np.all(grass[:, :, 1] > grass[:, :, 0])

    patch = dirt((300, 200), np.random.default_rng(0))
    alpha = pygame_display.surfarray.array_alpha(patch)
    soil = pixels(patch)[alpha == 255]
    assert np.all(soil[:, 0] > soil[:, 1])
    assert alpha[0, 0] == 0 and alpha[299, 199] == 0  # rounded corners
    assert alpha[150, 100] == 255


# --- 4.3 where the fence and the gate go ---


def plan(entry: str):
    from farm.render.background import fence_plan

    layout = FarmLayout.from_config(FarmConfig().world, entry)
    return fence_plan(layout, entry, (93, 44), (150, 56))


def contains(rect, point) -> bool:
    return rect.collidepoint(point)


def test_fence_on_every_side():
    fence = plan("gate")
    gate = fence.gate
    sides = [run.side for run in fence.runs]
    assert sides == ["left", "right", "top", "bottom", "bottom"]
    for run in fence.runs:
        horizontal = run.side in ("top", "bottom")

        def span(rect, horizontal=horizontal):
            return (rect.left, rect.right) if horizontal else (rect.top, rect.bottom)

        ends = [span(rect) for rect in run.segments]
        assert ends[0][0] == pytest.approx(run.start, abs=1)
        assert ends[-1][1] == pytest.approx(run.end, abs=1)
        for (start, _), (next_start, _) in zip(ends, ends[1:], strict=False):
            # Each segment starts on the previous one's second post: they share it.
            # Within a pixel or two: the run's ends are fixed, so the spacing is not exact.
            assert next_start - start == pytest.approx(POST_TO_POST, abs=2.5)
    by_side = {run.side: run for run in fence.runs[:3]}
    assert by_side["top"].start < 25 and by_side["top"].end > 2125  # corner to corner
    assert by_side["left"].start < 25 and by_side["left"].end > 1175
    left, right = fence.runs[3:]
    assert left.start < 25 and left.end > gate.left  # from the corner to the gate
    assert right.start < gate.right and right.end > 2125


def test_gate_in_the_middle_of_the_bottom_fence():
    for entry in ("gate", "corners"):
        gate = plan(entry).gate
        assert gate.centerx == 1075
        assert gate.top >= 1100 and gate.bottom <= 1200


def test_closed_corners():
    fence = plan("gate")
    for corner in CORNERS:
        across = [r for run in fence.runs[2:] for r in run.segments if contains(r, corner)]
        down = [r for run in fence.runs[:2] for r in run.segments if contains(r, corner)]
        assert across and down, corner


def test_corner_openings_of_an_older_run():
    fence = plan("corners")
    rects = [rect for run in fence.runs for rect in run.segments] + [fence.gate]
    for corner in CORNERS:
        assert not any(contains(rect, corner) for rect in rects), corner


# --- 4.4 the background ---


def test_dirt_courtyard_on_a_green_lawn(renderer):
    background = pixels(renderer.background)
    red, green, _ = background[1075, 600]
    assert red > green
    red, green, _ = background[400, 600]
    assert green > red


def test_wood_at_the_closed_corners(renderer, corners_renderer):
    closed, open_ = pixels(renderer.background), pixels(corners_renderer.background)
    for x, y in CORNERS:
        assert closed[x, y, 0] > closed[x, y, 1], (x, y)  # wood: more red than green
        assert open_[x, y, 1] > open_[x, y, 0], (x, y)  # lawn


def test_vignette(renderer):
    background = pixels(renderer.background)
    corner = background[:3, :3, 1].mean()  # lawn, outside the fence
    center = background[300:500, 550:650, 1].mean()  # lawn, left of the courtyard
    assert corner < 0.9 * center


def test_the_background_is_built_quickly(assets):
    import time

    from farm.render.background import render_background

    config = FarmConfig()
    layout = FarmLayout.from_config(config.world, "gate")
    start = time.perf_counter()
    render_background(layout, assets, config.render, "gate")
    assert time.perf_counter() - start < 0.5


# --- 5.1 when the gate opens ---


def openness_at(config: FarmConfig, tick: int) -> float:
    from farm.render.gate import gate_arrivals, gate_openness

    return gate_openness(tick, gate_arrivals(config, tick))


def test_the_gate_opens_for_each_fox():
    config = FarmConfig()
    assert openness_at(config, 0) == 0
    assert openness_at(config, 66) == 0
    assert openness_at(config, 67) == pytest.approx(1 / 12)
    assert openness_at(config, 72) == pytest.approx(0.5)
    assert all(openness_at(config, t) == 1 for t in range(78, 201))
    assert 0 < openness_at(config, 201) < 1
    assert openness_at(config, 212) == 0
    assert openness_at(config, 600) == 0
    assert openness_at(config, 690) == 1
    assert openness_at(config, 722) == 0


def test_the_gate_stays_closed_without_foxes_at_the_gate():
    for config in (config_with("corners"), config_with(count=0, new_fox_every_s=None)):
        assert all(openness_at(config, t) == 0 for t in range(0, 800))


def test_the_open_leaves(assets, pygame_display):
    from farm.render.gate import GateLeaves

    leaves = GateLeaves(assets.gate)
    gate = pygame_display.Rect(1000, 1141, 150, 56)
    canvas = pygame_display.Surface((2150, 1200))
    closed = leaves.draw(canvas, gate, 0.0)
    opened = leaves.draw(canvas, gate, 1.0)
    for shut, swung in zip(closed, opened, strict=True):
        assert swung.width == pytest.approx(0.18 * shut.width, abs=1)
    assert opened[0].left == closed[0].left  # the left leaf's hinge stays in place
    assert opened[1].right == closed[1].right
    assert closed[0].right == closed[1].left  # closed, the leaves meet
    assert opened[1].left - opened[0].right > 70  # open, a 40-pixel fox fits between them


# --- 5.2 the gate in frames ---


def quiet_world(entry: str = "gate") -> World:
    """Three critters of each species and no apples, at tick 0. Not to be stepped: with so
    few critters, the round is soon over."""
    config = FarmConfig(
        critters=CritterConfig(per_species=3),
        apples=AppleConfig(initial_count=0, spawn_interval_ticks=10**6, max_count=5),
        foxes=FoxConfig(entry=entry),
    )
    world = World(config, seed=0, genomes=random_population(config, 0))
    world.critters.pos[:] = [(1500 + 30 * k, 300) for k in range(9)]  # far from everything
    return world


def default_world(entry: str = "gate") -> World:
    config = config_with(entry)
    return World(config, seed=0, genomes=random_population(config, 0))


def step_to(world: World, tick: int) -> World:
    while world.tick < tick:
        world.step()
    return world


def gate_area(renderer, frame, openness: float) -> bool:
    """Whether the gate area of `frame` shows the background with the leaves at `openness`."""
    expected = renderer.background.copy()
    renderer.leaves.draw(expected, renderer.gate, openness)
    g = renderer.gate
    region = (slice(g.left, g.right), slice(g.top, g.bottom))
    return np.array_equal(pixels(frame)[region], pixels(expected)[region])


def clear_the_gate(world: World) -> None:
    """Move every critter and fox far from the gate, and take the apples away."""
    world.critters.pos[:] = (400, 400)
    world.foxes.pos[:] = (1600, 400)
    world.apple_active[:] = False


def test_closed_at_the_start(renderer):
    world = quiet_world()
    assert renderer.gate_openness(world) == 0
    assert gate_area(renderer, renderer.render(world), 0.0)


def test_open_for_the_first_foxes(renderer):
    world = step_to(default_world(), 90)
    for _ in range(90, 181):
        assert renderer.gate_openness(world) == 1, world.tick
        world.step()
    world = step_to(default_world(), 150)
    clear_the_gate(world)
    assert gate_area(renderer, renderer.render(world), 1.0)


def test_closed_between_new_foxes(renderer):
    world = step_to(default_world(), 600)
    assert renderer.gate_openness(world) == 0
    clear_the_gate(world)
    assert gate_area(renderer, renderer.render(world), 0.0)
    step_to(world, 690)
    assert renderer.gate_openness(world) == 1


def test_closed_for_an_older_run(corners_renderer):
    world = default_world("corners")
    for _ in range(701):
        assert corners_renderer.gate_openness(world) == 0, world.tick
        world.step()


def test_closed_on_the_empty_farm(renderer):
    world = World(FarmConfig(), seed=0)
    step_to(world, 90)
    assert renderer.gate_openness(world) == 0


def test_the_same_gate_in_a_snapshot(renderer, tmp_path, pygame_display):
    from farm import replay
    from farm.app import Playback, advance, overlay, species_count
    from tests.test_app import run_farm

    out = tmp_path / "frame.png"
    result = run_farm("snapshot", "--random", "--ticks", "150", "--out", str(out))
    assert result.returncode == 0, result.stderr

    r = replay.random_brains(FarmConfig(), 0)
    world = r.new_world()
    advance(world, 150)
    frame = renderer.render(world, overlay(r, world, Playback(species_count(r))))
    assert np.array_equal(pixels(pygame_display.image.load(out)), pixels(frame))


# --- 5.3 shadows ---


def lone_critter(renderer, alive: bool, x: float = 400, y: float = 900) -> np.ndarray:
    """A frame with the bird at (x, y), alive or dead, and nothing else near it."""
    world = quiet_world()
    world.critters.pos[0] = (x, y)
    world.critters.heading[0] = -np.pi / 2  # the heading marker on top
    world.critters.alive[0] = alive
    renderer.show_gauges = False
    try:
        return pixels(renderer.render(world))
    finally:
        renderer.show_gauges = True


def test_shadow_under_a_critter(renderer):
    radius = 14
    with_bird, without = lone_critter(renderer, True), lone_critter(renderer, False)
    below = (slice(392, 409), 900 + radius + 2)  # just under the sprite
    assert with_bird[below].sum() < 0.97 * without[below].sum()


def test_no_shadow_for_a_dead_critter(renderer):
    dead = lone_critter(renderer, False)
    background = pixels(renderer.background)
    around = (slice(360, 440), slice(860, 940))
    assert np.array_equal(dead[around], background[around])


def test_shadows_do_not_cover_sprites_of_their_kind(renderer, pygame_display):
    world = quiet_world()
    upper, lower = (600, 600), (600, 629)  # sprites 28 tall: they do not touch
    world.critters.pos[[0, 3]] = [upper, lower]  # a bird above a rabbit
    world.critters.heading[[0, 3]] = [-np.pi / 2, np.pi / 2]  # markers point away
    renderer.show_gauges = False
    try:
        both = pixels(renderer.render(world))
        world.critters.alive[0] = False
        alone = pixels(renderer.render(world))
    finally:
        renderer.show_gauges = True

    sprite = renderer.assets.critters[world.critters.species[3]]
    rect = sprite.get_rect(center=lower)
    opaque = pygame_display.surfarray.array_alpha(sprite) == 255
    region = (slice(rect.left, rect.right), slice(rect.top, rect.bottom))
    assert np.array_equal(both[region][opaque], alone[region][opaque])
    assert not np.array_equal(both[region], alone[region])  # the shadow reaches the lower one


def test_a_frame_is_drawn_quickly(renderer):
    import time

    world = step_to(default_world(), 100)
    start = time.perf_counter()
    for _ in range(20):
        renderer.render(world)
    assert (time.perf_counter() - start) / 20 < 0.003


# --- 5.4 HUD pill ---


def test_the_hud_pill(renderer):
    from farm.render.frame import HUD_PADDING, HUD_TOP, end_text, hud_text

    world = quiet_world()
    frame = pixels(renderer.render(world))
    c = world.critters
    text = hud_text(
        0, 0.0, 0, world.config.apples.max_count, c.alive_by_species(), c.deaths_by_cause()
    )
    assert end_text(world) is None
    width, height = renderer.font.size(text)
    box = width + 2 * HUD_PADDING[0]
    left, right = 1075 - box // 2, 1075 - box // 2 + box
    y = HUD_TOP + HUD_PADDING[1] + height // 2
    background = pixels(renderer.background)
    for x in (left + 8, right - 8):  # the pill's rounded ends, where there is no text
        assert frame[x, y].sum() < 0.7 * background[x, y].sum()


def test_hiding_the_hud(renderer):
    import pygame

    from farm.render.frame import HUD_PADDING, HUD_TOP, hud_text

    world = quiet_world()
    with_hud = pixels(renderer.render(world)).copy()
    renderer.show_hud = False
    try:
        without = pixels(renderer.render(world))
    finally:
        renderer.show_hud = True
    c = world.critters
    text = hud_text(
        0, 0.0, 0, world.config.apples.max_count, c.alive_by_species(), c.deaths_by_cause()
    )
    width, height = renderer.font.render(text, True, (0, 0, 0)).get_size()
    pill = pygame.Rect(0, 0, width + 2 * HUD_PADDING[0], height + 2 * HUD_PADDING[1])
    pill.midtop = (1075, HUD_TOP)
    inside = np.zeros(with_hud.shape[:2], dtype=bool)
    inside[pill.left : pill.right, pill.top : pill.bottom] = True
    assert np.array_equal(with_hud[~inside], without[~inside])
    assert not np.array_equal(with_hud[inside], without[inside])
