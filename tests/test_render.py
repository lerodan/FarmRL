import shutil

import numpy as np
import pytest

from farm.config import FarmConfig
from farm.sim.world import World


@pytest.fixture(scope="module")
def renderer(pygame_display):
    from farm.render.assets import load_assets
    from farm.render.frame import FrameRenderer
    from farm.sim.layout import FarmLayout

    config = FarmConfig()
    assets = load_assets(config.world.tile_size, config.apples.radius)
    return FrameRenderer(config, FarmLayout.from_config(config.world), assets)


def pixels(surface) -> np.ndarray:
    import pygame

    return pygame.surfarray.array3d(surface).copy()


# --- 4.1 assets ---


def test_missing_asset_is_named(pygame_display, tmp_path):
    from farm.render.assets import REQUIRED_FILES, MissingAssetError, assets_dir, load_assets

    for filename in REQUIRED_FILES.values():
        if filename != "apple.png":
            shutil.copy(assets_dir() / filename, tmp_path / filename)

    with pytest.raises(MissingAssetError, match=r"apple\.png"):
        load_assets(50, 10.0, directory=tmp_path)


def test_tiles_and_apple_are_scaled(pygame_display):
    from farm.render.assets import load_assets

    assets = load_assets(50, 10.0)
    assert assets.grass.get_size() == (50, 50)
    assert assets.fence.get_size() == (50, 50)
    assert max(assets.apple.get_size()) == 22


# --- 4.2 background ---


def test_background_is_full_size_and_independent_of_the_round_seed(pygame_display):
    from farm.render.assets import load_assets
    from farm.render.background import render_background

    a, b = World(FarmConfig(), seed=1), World(FarmConfig(), seed=2)
    assets = load_assets(50, 10.0)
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
