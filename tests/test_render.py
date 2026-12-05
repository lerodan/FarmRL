import shutil

import numpy as np
import pytest

from farm.config import AppleConfig, CritterConfig, FarmConfig, FoxConfig
from farm.sim.critters import DeathCause, random_population
from farm.sim.world import World


@pytest.fixture(scope="module")
def renderer(pygame_display):
    from farm.render.assets import load_assets
    from farm.render.frame import FrameRenderer
    from farm.sim.layout import FarmLayout

    config = FarmConfig()
    return FrameRenderer(
        config, FarmLayout.from_config(config.world, config.foxes.entry), load_assets(config)
    )


def pixels(surface) -> np.ndarray:
    import pygame

    return pygame.surfarray.array3d(surface).copy()


# --- 4.1 assets ---


@pytest.mark.parametrize("missing", ["apple.png", "mouse.png", "fox.png", "gate.png"])
def test_missing_asset_is_named(pygame_display, tmp_path, missing):
    from farm.render.assets import MissingAssetError, assets_dir, load_assets, required_files

    config = FarmConfig()
    for filename in required_files(config):
        if filename != missing:
            shutil.copy(assets_dir() / filename, tmp_path / filename)

    with pytest.raises(MissingAssetError, match=missing.replace(".", r"\.")):
        load_assets(config, directory=tmp_path)


def test_apple_is_scaled(pygame_display):
    from farm.render.assets import load_assets

    assets = load_assets(FarmConfig())
    assert max(assets.apple.get_size()) == 22


# --- 4.2 background ---


def test_background_is_full_size_and_independent_of_the_round_seed(pygame_display):
    from farm.render.assets import load_assets
    from farm.render.background import render_background

    a, b = World(FarmConfig(), seed=1), World(FarmConfig(), seed=2)
    assets = load_assets(FarmConfig())
    background_a = render_background(a.layout, assets, a.config.render, "gate")
    background_b = render_background(b.layout, assets, b.config.render, "gate")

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

    assert hud_text(world.tick, world.seconds, world.apple_count, 200) == (
        "tick 60 · 2.0 s · apples 130/200"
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

    from farm.render.frame import draw_apples, draw_shadows

    frames, apple_rects = [], []
    for seed in (1, 2):
        world = World(FarmConfig(), seed=seed)
        frames.append(pixels(renderer.render(world)))
        apples = world.apple_positions()
        apple_rects += draw_apples(pygame.Surface((1, 1)), apples, renderer.assets.apple)
        apple_rects += draw_shadows(pygame.Surface((1, 1)), apples, renderer.shadows["apple"])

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


def critter_world(per_species: int = 40, seed: int = 0, entry: str = "corners") -> World:
    """A world without apples. Its foxes come in through the corners by default, so they are
    on the field from tick 0, for tests that move them by hand."""
    config = FarmConfig(
        critters=CritterConfig(per_species=per_species),
        apples=AppleConfig(initial_count=0, spawn_interval_ticks=10**6, max_count=5),
        foxes=FoxConfig(entry=entry),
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
    from farm.render.frame import draw_gauges
    from farm.render.style import GAUGE_EMPTY, GAUGE_FULL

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
    from farm.render.frame import gauge_fill
    from farm.render.style import GAUGE_EMPTY, GAUGE_FULL, GAUGE_HALF, gauge_color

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


# --- 5.1 / 5.2 foxes on screen ---


def test_fox_sprite_size(renderer):
    w, h = renderer.assets.fox.get_size()
    assert w <= 40 and h <= 40
    assert max(w, h) == 40


def center_pixel(sprite) -> tuple[int, int, int]:
    """The sprite's pixel that lands on its position when drawn centered."""
    rect = sprite.get_rect(center=(0, 0))
    return tuple(sprite.get_at((-rect.left, -rect.top)))[:3]


def test_foxes_at_the_start(renderer):
    world = critter_world(entry="gate")
    assert world.foxes.count == 0
    frame = pixels(renderer.render(world))
    closed = renderer.background.copy()
    renderer.leaves.draw(closed, renderer.gate, 0.0)
    gate = renderer.gate
    region = (slice(gate.left, gate.right), slice(gate.top, gate.bottom))
    assert np.array_equal(frame[region], pixels(closed)[region])  # nobody in the gate


def test_the_first_fox_in_the_gate(renderer, pygame_display):
    from farm.render.frame import draw_foxes

    world = critter_world(entry="gate")
    while world.tick < 90:
        world.step()
    canvas = pygame_display.Surface((2150, 1200))
    rects = draw_foxes(canvas, world.foxes.pos, renderer.assets.fox)
    assert [rect.center for rect in rects] == [(1075, 1175)]
    frame = pixels(renderer.render(world))
    assert np.abs(frame[1075, 1175].astype(int) - center_pixel(renderer.assets.fox)).max() <= 4


def test_foxes_at_the_start_of_an_older_run(renderer, pygame_display):
    from farm.render.frame import draw_foxes

    world = critter_world()
    canvas = pygame_display.Surface((2150, 1200))
    rects = draw_foxes(canvas, world.foxes.pos, renderer.assets.fox)
    assert [rect.center for rect in rects] == [(25, 25), (2125, 25), (25, 1175), (2125, 1175)]
    assert all(rect.size == renderer.assets.fox.get_size() for rect in rects)

    frame = pixels(renderer.render(world))
    background = pixels(renderer.background)
    fox = center_pixel(renderer.assets.fox)
    for x, y in [(25, 25), (2125, 1175)]:
        assert np.abs(frame[x, y].astype(int) - fox).max() <= 4
        assert not np.array_equal(frame[x, y], background[x, y])


def test_foxes_above_critters(renderer):
    world = critter_world(per_species=1)
    world.critters.pos[0] = (600, 600)  # the bird under a resting fox
    world.critters.heading[0] = EAST
    world.foxes.pos[0] = (600, 600)
    with_fox = pixels(renderer.render(world))[600, 600]
    world.foxes.pos[0] = (25, 25)
    bird_only = pixels(renderer.render(world))[600, 600]

    assert np.abs(with_fox.astype(int) - center_pixel(renderer.assets.fox)).max() <= 4
    assert np.abs(with_fox.astype(int) - bird_only).max() > 50


# --- 5.3 HUD with deaths and the end of the round ---


def test_hud_with_deaths():
    from farm.render.frame import hud_text

    alive = [("bird", 40), ("rabbit", 38), ("mouse", 40)]
    deaths = [("starved", 1), ("caught", 1)]
    assert hud_text(600, 20.0, 85, 110, alive, deaths) == (
        "tick 600 · 20.0 s · apples 85/110 · bird 40 · rabbit 38 · mouse 40 · starved 1 · caught 1"
    )


@pytest.mark.parametrize("reason", ["few critters left", "tick cap"])
def test_hud_at_the_end_of_the_round(reason):
    from farm.render.frame import hud_text

    alive = [("bird", 2), ("rabbit", 2), ("mouse", 2)]
    deaths = [("starved", 70), ("caught", 44)]
    assert hud_text(812, 812 / 30, 85, 110, alive, deaths, reason) == (
        "tick 812 · 27.1 s · apples 85/110 · bird 2 · rabbit 2 · mouse 2"
        f" · starved 70 · caught 44 · round over: {reason}"
    )


def test_hud_reads_the_deaths():
    world = critter_world()
    critters = world.critters
    critters.kill(np.array([0]), 5, DeathCause.STARVED)
    critters.kill(np.array([50, 90]), 5, DeathCause.CAUGHT)
    assert critters.deaths_by_cause() == [("starved", 1), ("caught", 2)]


def test_hud_says_when_the_round_is_over(renderer, monkeypatch):
    import farm.render.frame as frame

    texts = []
    monkeypatch.setattr(frame, "draw_hud", lambda surface, font, text: texts.append(text))
    renderer.render(critter_world(per_species=1))  # 1 per species: over at tick 0
    renderer.render(World(FarmConfig(), seed=0))
    assert texts[0].endswith(" · starved 0 · caught 0 · round over: few critters left")
    assert texts[1] == "tick 0 · 0.0 s · apples 70/200"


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
        surface.blit(renderer.assets.apple, (0, 0))  # transparent around the apple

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


# --- S5: stars, highlight, sensor lines, HUD of replays ---

ELITES = [0, 1, 40, 41, 80, 81]


def elite_mask(rows=ELITES, n: int = 120) -> np.ndarray:
    mask = np.zeros(n, dtype=bool)
    mask[rows] = True
    return mask


def near(pixel, color, tolerance: int = 4) -> bool:
    return np.abs(np.asarray(pixel[:3], dtype=int) - color).max() <= tolerance


def test_stars_over_the_elites(renderer, pygame_display):
    from farm.render.frame import STAR_GAP, draw_stars, gauge_rect

    world = critter_world()
    canvas = pygame_display.Surface((2150, 1200))
    rects = draw_stars(canvas, world.critters, elite_mask(), renderer.star)

    assert len(rects) == 6
    for rect, row in zip(rects, ELITES, strict=True):
        x, y = world.critters.pos[row]
        assert rect.centerx == round(x)
        assert rect.bottom == gauge_rect(x, y, world.critters.radius).top - STAR_GAP


def test_a_dead_elite_has_no_star(renderer, pygame_display):
    from farm.render.frame import draw_stars

    world = critter_world()
    world.critters.kill([41], 1, DeathCause.CAUGHT)
    canvas = pygame_display.Surface((2150, 1200))
    rects = draw_stars(canvas, world.critters, elite_mask(), renderer.star)

    assert len(rects) == 5
    x, y = world.critters.pos[41]
    assert all(rect.centerx != round(x) or rect.bottom > y - 30 for rect in rects)


def test_no_stars_without_elites(renderer, pygame_display):
    from farm.render.frame import Overlay, draw_stars

    world = critter_world()
    canvas = pygame_display.Surface((2150, 1200))
    assert draw_stars(canvas, world.critters, np.zeros(120, dtype=bool), renderer.star) == []
    plain = pixels(renderer.render(world))
    none = pixels(renderer.render(world, Overlay(elite=np.zeros(120, dtype=bool))))
    assert np.array_equal(plain, none)


def star_center(world, row: int, renderer) -> tuple[int, int]:
    from farm.render.frame import star_rect

    x, y = world.critters.pos[row]
    return star_rect(x, y, world.critters.radius, renderer.star).center


def test_star_with_gauges_hidden(renderer):
    from farm.render.frame import Overlay
    from farm.render.style import STAR_COLOR

    world = critter_world(per_species=1)
    world.critters.pos[0] = (600, 600)
    overlay = Overlay(elite=np.array([True, False, False]))
    shown = pixels(renderer.render(world, overlay))
    renderer.show_gauges = False
    try:
        hidden = pixels(renderer.render(world, overlay))
    finally:
        renderer.show_gauges = True
    x, y = star_center(world, 0, renderer)
    assert near(shown[x, y], STAR_COLOR)
    assert near(hidden[x, y], STAR_COLOR)


def test_stars_on_top(renderer):
    from farm.render.frame import Overlay
    from farm.render.style import STAR_COLOR

    world = critter_world(per_species=1)
    world.critters.pos[0] = (600, 600)
    x, y = star_center(world, 0, renderer)
    world.foxes.pos[0] = (x, y)  # a fox right over the star
    frame = pixels(renderer.render(world, Overlay(elite=np.array([True, False, False]))))
    assert near(frame[x, y], STAR_COLOR)


def sensor_scene(apples: bool = True) -> World:
    """The highlighted bird at (1000, 700), a rabbit at (1000, 750), the mouse far away, an
    apple at (1100, 700) and the only two foxes at (1000, 500) and (1600, 700)."""
    config = FarmConfig(
        critters=CritterConfig(per_species=1),
        apples=AppleConfig(initial_count=0, spawn_interval_ticks=10**6, max_count=5),
        foxes=FoxConfig(count=2, entry="corners"),
    )
    world = World(config, seed=0, genomes=random_population(config, 0))
    world.critters.pos[:] = [(1000, 700), (1000, 750), (300, 300)]
    world.foxes.pos[:] = [(1000, 500), (1600, 700)]
    if apples:
        world.apple_pos[0] = (1100, 700)
        world.apple_active[0] = True
    return world


def test_lines_to_every_target(renderer, pygame_display):
    from farm.render.frame import RING_COLOR, Overlay, draw_sensor_lines
    from farm.render.style import LINE_COLORS

    world = sensor_scene()
    canvas = pygame_display.Surface((2150, 1200))
    drawn = draw_sensor_lines(canvas, world.critters.pos[0], world.sensed_targets(0))
    assert sorted(drawn) == sorted(
        [
            ("apple", (1000, 700), (1100, 700)),
            ("fox_1", (1000, 700), (1000, 500)),
            ("fox_2", (1000, 700), (1600, 700)),
            ("fence", (1000, 700), (1000, 1150)),
            ("neighbor", (1000, 700), (1000, 750)),
        ]
    )

    frame = pixels(renderer.render(world, Overlay(highlight=0)))
    assert near(frame[1050, 700], LINE_COLORS["apple"])
    assert near(frame[1000, 600], LINE_COLORS["fox_1"])
    assert near(frame[1300, 700], LINE_COLORS["fox_2"])
    assert near(frame[1000, 1000], LINE_COLORS["fence"])
    assert any(near(frame[x, 700], RING_COLOR) for x in (979, 980, 981))  # the ring, left side


def test_no_apple_line_without_apples(pygame_display):
    from farm.render.frame import draw_sensor_lines

    world = sensor_scene(apples=False)
    canvas = pygame_display.Surface((2150, 1200))
    drawn = draw_sensor_lines(canvas, world.critters.pos[0], world.sensed_targets(0))
    assert sorted(kind for kind, _, _ in drawn) == ["fence", "fox_1", "fox_2", "neighbor"]


def test_no_highlight_for_a_dead_critter(renderer):
    from farm.render.frame import Overlay

    world = sensor_scene()
    world.critters.kill([0], 1, DeathCause.CAUGHT)
    assert np.array_equal(
        pixels(renderer.render(world, Overlay(highlight=0))), pixels(renderer.render(world))
    )


def test_hud_of_a_level():
    from farm.render.frame import hud_text

    text = hud_text(600, 20.0, 85, 110, label="gen 40 (good)", paused=True, speed=2.0)
    assert text == "gen 40 (good) · tick 600 · 20.0 s · apples 85/110 · paused · ×2"


def test_hud_at_normal_playback():
    from farm.render.frame import hud_text

    text = hud_text(90, 3.0, 85, 110, label="gen 3")
    assert text == "gen 3 · tick 90 · 3.0 s · apples 85/110"
    assert "paused" not in text and "×" not in text


def test_hud_of_the_best_mix_and_slow_playback():
    from farm.render.frame import hud_text

    alive = [("bird", 40), ("rabbit", 40), ("mouse", 40)]
    text = hud_text(0, 0.0, 70, 110, alive, label="best mix", speed=0.25)
    assert text.startswith("best mix · tick 0 · ")
    assert text.endswith("mouse 40 · ×0.25")


def test_hud_reads_the_overlay(renderer, monkeypatch):
    import farm.render.frame as frame
    from farm.render.frame import Overlay

    seen = []
    monkeypatch.setattr(frame, "draw_hud", lambda surface, font, text: seen.append(text))
    renderer.render(critter_world(), Overlay(label="gen 7", paused=True, speed=8.0))
    assert seen[0].startswith("gen 7 · tick 0 · ")
    assert seen[0].endswith(" · paused · ×8")


def test_the_hud_says_when_no_critter_is_left():
    from farm.config import RoundConfig
    from farm.render.frame import end_text

    world = critter_world(per_species=1)
    assert end_text(world) == "few critters left"
    config = FarmConfig(critters=CritterConfig(per_species=1), round=RoundConfig(end_alive=0))
    world = World(config, seed=0, genomes=random_population(config, 0))
    assert end_text(world) is None
    world.critters.kill(np.arange(3), 0, DeathCause.STARVED)
    world.step()
    assert end_text(world) == "no critters left"
