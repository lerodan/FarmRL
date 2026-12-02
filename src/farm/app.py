"""Application loops: the watch window and headless snapshots."""

import math
import os
from pathlib import Path

from farm.config import FarmConfig
from farm.sim.world import World

SCREEN_RESERVE = 0.10
"""Fraction of the desktop height left free for the menu bar and the window title bar."""


def fit_scale(desktop_w: int, desktop_h: int, frame_w: int, frame_h: int) -> float:
    """Largest scale, at most 1.0 and rounded down to 2 decimals, that fits the frame on screen."""
    usable_h = desktop_h * (1 - SCREEN_RESERVE)
    scale = min(1.0, desktop_w / frame_w, usable_h / frame_h)
    return math.floor(scale * 100) / 100


def watch_empty(config: FarmConfig, seed: int, scale: float | None = None) -> None:
    """Open a window and run the farm with apples only, until it is closed or Esc is pressed."""
    from farm.render.assets import check_assets

    check_assets()  # fail before any window opens

    import pygame

    from farm.render.assets import load_assets
    from farm.render.frame import FrameRenderer

    pygame.display.init()
    try:
        frame_w, frame_h = config.world.width, config.world.height
        if scale is None:
            desktop_w, desktop_h = pygame.display.get_desktop_sizes()[0]
            scale = fit_scale(desktop_w, desktop_h, frame_w, frame_h)
        window_size = (round(frame_w * scale), round(frame_h * scale))
        screen = pygame.display.set_mode(window_size)
        pygame.display.set_caption(f"Farm — empty farm (seed {seed})")

        world = World(config, seed)
        assets = load_assets(config.world.tile_size, config.apples.radius)
        renderer = FrameRenderer(config, world.layout, assets)
        clock = pygame.time.Clock()

        while not _quit_requested(pygame):
            frame = renderer.render(world)
            if window_size == frame.get_size():
                screen.blit(frame, (0, 0))
            else:
                screen.blit(pygame.transform.smoothscale(frame, window_size), (0, 0))
            pygame.display.flip()
            clock.tick(config.world.ticks_per_second)
            world.step()
    finally:
        pygame.quit()


def snapshot_empty(config: FarmConfig, seed: int, ticks: int, out: Path) -> None:
    """Run the farm for `ticks` ticks without a window and save the frame as a PNG."""
    from farm.render.assets import check_assets

    check_assets()
    os.environ["SDL_VIDEODRIVER"] = "dummy"

    import pygame

    from farm.render.assets import load_assets
    from farm.render.frame import FrameRenderer

    world = World(config, seed)
    for _ in range(ticks):
        world.step()

    pygame.display.init()
    try:
        pygame.display.set_mode((1, 1))
        assets = load_assets(config.world.tile_size, config.apples.radius)
        frame = FrameRenderer(config, world.layout, assets).render(world)
        out.parent.mkdir(parents=True, exist_ok=True)
        pygame.image.save(frame, out)
    finally:
        pygame.quit()


def _quit_requested(pygame) -> bool:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            return True
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return True
    return False
