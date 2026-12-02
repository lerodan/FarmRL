import shutil

import numpy as np
import pytest

from farm.config import AppleConfig, CritterConfig, FarmConfig
from farm.sim.critters import random_population
from farm.sim.world import World


@pytest.fixture(scope="module")
def renderer(pygame_display):
    from farm.render.assets import load_assets
    from farm.render.frame import FrameRenderer
    from farm.sim.layout import FarmLayout

    config = FarmConfig()
    return FrameRenderer(config, FarmLayout.from_config(config.world), load_assets(config))


def pixels(surface) -> np.ndarray:
    import pygame

    return pygame.surfarray.array3d(surface).copy()


# --- 4.1 assets ---


@pytest.mark.parametrize("missing", ["apple.png", "mouse.png"])
def test_missing_asset_is_named(pygame_display, tmp_path, missing):
    from farm.render.assets import MissingAssetError, assets_dir, load_assets, required_files

    config = FarmConfig()
    for filename in required_files(config):
        if filename != missing:
            shutil.copy(assets_dir() / filename, tmp_path / filename)

    with pytest.raises(MissingAssetError, match=missing.replace(".", r"\.")):
        load_assets(config, directory=tmp_path)


def test_tiles_and_apple_are_scaled(pygame_display):
    from farm.render.assets import load_assets

    assets = load_assets(FarmConfig())
    assert assets.grass.get_size() == (50, 50)
    assert assets.fence.get_size() == (50, 50)
    assert max(assets.apple.get_size()) == 22


# --- 4.2 background ---


def test_background_is_full_size_and_independent_of_the_round_seed(pygame_display):
    from farm.render.assets import load_assets
    from farm.render.background import render_background

    a, b = World(FarmConfig(), seed=1), World(FarmConfig(), seed=2)
    assets = load_assets(FarmConfig())
    background_a = render_background(a.layout, assets, a.config.render)
    background_b = render_background(b.layout, assets, b.config.render)

    assert background_a.get_size() == (2150, 1200)
    assert np.array_equal(pixels(background_a), pixels(background_b))


# --- 4.3 frame ---


def test_hud_text():
    from farm.render.frame import hud_text

    assert hud_text(60, 2.0, 85, 110) == "tick 60 · 2.0 s · apples 85/110"


def test_hud_reads_the_world(renderer):
    world = World(FarmConfig(), seed=0)
    for _ in range(60):
        world.step()
    from farm.render.frame import hud_text

    assert hud_text(world.tick, world.seconds, world.apple_count, 110) == (
        "tick 60 · 2.0 s · apples 85/110"
    )


def test_one_apple_sprite_per_apple(renderer, pygame_display):
    from farm.render.frame import draw_apples

    world = World(FarmConfig(), seed=0)
    canvas = pygame_display.Surface((2150, 1200))
    rects = draw_apples(canvas, world.apple_positions(), renderer.assets.apple)

    assert len(rects) == 70
    centers = np.array([rect.center for rect in rects])
    assert np.all(np.abs(centers - world.apple_positions()) <= 1)


def test_same_farm_for_every_seed(renderer):
    import pygame

    from farm.render.frame import draw_apples

    frames, apple_rects = [], []
    for seed in (1, 2):
        world = World(FarmConfig(), seed=seed)
        frames.append(pixels(renderer.render(world)))
        apple_rects += draw_apples(
            pygame.Surface((1, 1)), world.apple_positions(), renderer.assets.apple
        )

    differ = np.any(frames[0] != frames[1], axis=2)
    assert differ.any(), "different seeds should place apples differently"
    covered = np.zeros(differ.shape, dtype=bool)
    for rect in apple_rects:
        covered[rect.left : rect.right, rect.top : rect.bottom] = True
    assert not np.any(differ & ~covered), "pixels outside apples must be identical"


# --- 4.1 critter sprites ---


def test_critter_sprite_size(renderer):
    sprites = renderer.assets.critters
    assert len(sprites) == 3
    for sprite in sprites:
        w, h = sprite.get_size()
        assert w <= 28 and h <= 28
        assert max(w, h) == 28  # it spans the square from one side to the opposite one


# --- 4.2 critters on screen ---

EAST = 0.0


def critter_world(per_species: int = 40, seed: int = 0) -> World:
    config = FarmConfig(
        critters=CritterConfig(per_species=per_species),
        apples=AppleConfig(initial_count=0, spawn_interval_ticks=10**6, max_count=5),
    )
    return World(config, seed=seed, genomes=random_population(config, seed))


def test_one_sprite_per_living_critter(renderer, pygame_display):
    from farm.render.frame import draw_critters

    world = critter_world()
    critters = world.critters
    dead = [0, 41, 42, 85, 119]
    critters.alive[dead] = False

    canvas = pygame_display.Surface((2150, 1200))
    drawn = draw_critters(canvas, critters, renderer.assets.critters)

    assert len(drawn) == 115
    living = np.flatnonzero(critters.alive)
    centers = np.array([rect.center for _, rect in drawn])
    assert np.all(np.abs(centers - critters.pos[living]) <= 1)
    assert [species for species, _ in drawn] == critters.species[living].tolist()
    sizes = [rect.size for _, rect in drawn]
    assert sizes == [renderer.assets.critters[s].get_size() for s in critters.species[living]]


def test_critters_above_apples(renderer):
    world = critter_world(per_species=1)
    world.apple_pos[0] = (300, 300)
    world.apple_active[0] = True
    world.critters.pos[0] = (300, 300)  # the bird stands on the apple
    world.critters.heading[0] = EAST

    with_bird = pixels(renderer.render(world))[300, 300]
    bird = renderer.assets.critters[0]
    rect = bird.get_rect(center=(300, 300))
    expected = tuple(bird.get_at((300 - rect.left, 300 - rect.top)))[:3]
    world.critters.alive[0] = False
    apple_only = pixels(renderer.render(world))[300, 300]

    # The sprite art is about 99% opaque, so the apple shows through by a few levels at most.
    assert np.abs(with_bird.astype(int) - expected).max() <= 4
    assert np.abs(with_bird.astype(int) - apple_only).max() > 50


# --- 4.3 energy gauges ---


def gauge_row(surface_pixels: np.ndarray, x: float, y: float) -> np.ndarray:
    from farm.render.frame import gauge_rect

    rect = gauge_rect(x, y, 14.0)
    return surface_pixels[rect.left : rect.right, rect.centery].astype(int)


def test_gauge_follows_energy(pygame_display):
    from farm.render.frame import GAUGE_EMPTY, GAUGE_FULL, draw_gauges

    world = critter_world(per_species=1)
    critters = world.critters
    critters.pos[:] = [(400, 400), (800, 400), (1200, 400)]
    critters.energy[1] = critters.max_energy[1] / 4  # the rabbit is a quarter full

    canvas = pygame_display.Surface((2150, 1200))
    canvas.fill((128, 128, 128))
    draw_gauges(canvas, critters)
    image = pixels(canvas)
    full, quarter = gauge_row(image, 400, 400), gauge_row(image, 800, 400)

    def is_fill(row):
        # Unfilled parts show the dark translucent background over the gray canvas.
        return np.abs(row - row.mean(axis=1, keepdims=True)).max(axis=1) > 20

    assert is_fill(full).sum() == 24
    assert is_fill(quarter).sum() == 6
    assert is_fill(quarter)[:6].all()

    r, g, b = full[0]
    assert g > r and g > b, "a full gauge is green"
    color = quarter[0]
    to_red = np.linalg.norm(color - np.array(GAUGE_EMPTY))
    to_green = np.linalg.norm(color - np.array(GAUGE_FULL))
    assert to_red < to_green, "a quarter-full gauge is closer to red than to green"


def test_gauge_colors():
    from farm.render.frame import GAUGE_EMPTY, GAUGE_FULL, GAUGE_HALF, gauge_color, gauge_fill

    assert gauge_color(1.0) == GAUGE_FULL
    assert gauge_color(0.5) == GAUGE_HALF
    assert gauge_color(0.0) == GAUGE_EMPTY
    assert gauge_fill(1.0) == 24
    assert gauge_fill(0.25) == 6
    assert gauge_fill(0.0) == 0


def test_hiding_the_gauges(renderer):
    from farm.render.frame import gauge_rect

    world = critter_world(per_species=1)
    world.critters.pos[:] = [(400, 400), (800, 400), (1200, 400)]
    world.critters.heading[:] = EAST  # keep the heading markers out of the gauge area
    rect = gauge_rect(400, 400, 14.0)
    region = (slice(rect.left, rect.right), slice(rect.top, rect.bottom))
    background = pixels(renderer.background)[region]

    shown = pixels(renderer.render(world))[region]
    renderer.show_gauges = False
    try:
        hidden = pixels(renderer.render(world))[region]
    finally:
        renderer.show_gauges = True

    assert not np.array_equal(shown, background)
    assert np.array_equal(hidden, background)


# --- 4.4 HUD with critters ---


def test_hud_with_critters():
    from farm.render.frame import hud_text

    alive = [("bird", 40), ("rabbit", 38), ("mouse", 40)]
    assert hud_text(60, 2.0, 85, 110, alive) == (
        "tick 60 · 2.0 s · apples 85/110 · bird 40 · rabbit 38 · mouse 40"
    )
    assert hud_text(60, 2.0, 85, 110) == "tick 60 · 2.0 s · apples 85/110"


def test_hud_reads_the_critters():
    world = critter_world()
    world.critters.alive[[40, 41]] = False
    assert world.critters.alive_by_species() == [("bird", 40), ("rabbit", 38), ("mouse", 40)]


# --- frames stay opaque on a window with an alpha channel (macOS) ---
#
# On macOS the watch window has per-pixel alpha. A frame built in the display's format
# (`Surface().convert()`) got alpha bytes of 0 from blitting the sprites, and copying it to
# the window made the farm transparent: black background, and trails behind every critter.
# The test display (dummy driver) has no alpha, so these tests stand in a surface with
# per-pixel alpha for the window.

ARGB = (0xFF0000, 0x00FF00, 0x0000FF, 0xFF000000)


def window_alpha_after_copying(pygame, surface) -> int:
    window = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    window.blit(surface, (0, 0))
    return int(pygame.surfarray.array_alpha(window).min())


def test_why_frames_have_no_alpha_channel(renderer, pygame_display):
    pygame = pygame_display
    from farm.render.background import opaque_surface

    display_format = pygame.Surface((50, 50), 0, 32, ARGB)  # what convert() gives on macOS
    no_alpha = opaque_surface((50, 50))
    for surface in (display_format, no_alpha):
        surface.fill((255, 255, 255))
        surface.blit(renderer.assets.grass, (0, 0))

    assert window_alpha_after_copying(pygame, display_format) == 0
    assert window_alpha_after_copying(pygame, no_alpha) == 255


def test_frames_are_opaque_on_a_window_with_alpha(renderer, pygame_display):
    world = critter_world()
    assert renderer.background.get_masks()[3] == 0
    for _ in range(3):
        frame = renderer.render(world)
        assert frame.get_masks()[3] == 0
        assert window_alpha_after_copying(pygame_display, frame) == 255
        world.step()
