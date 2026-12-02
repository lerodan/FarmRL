"""Application loops: the watch window and headless snapshots."""

import math
import os
from pathlib import Path

from farm.config import FarmConfig
from farm.sim.critters import random_population
from farm.sim.world import World

SCREEN_RESERVE = 0.10
"""Fraction of the desktop height left free for the menu bar and the window title bar."""

MODES = {
    "empty": "empty farm",
    "random": "random brains",
}
"""What the farm runs with: mode name -> description for the window caption."""


def fit_scale(desktop_w: int, desktop_h: int, frame_w: int, frame_h: int) -> float:
    """Largest scale, at most 1.0 and rounded down to 2 decimals, that fits the frame on screen."""
    usable_h = desktop_h * (1 - SCREEN_RESERVE)
    scale = min(1.0, desktop_w / frame_w, usable_h / frame_h)
    return math.floor(scale * 100) / 100


def build_world(config: FarmConfig, mode: str, seed: int) -> World:
    """A new round for `mode`: apples only, or critters with brains drawn from `seed`."""
    if mode == "random":
        return World(config, seed, genomes=random_population(config, seed))
    if mode == "empty":
        return World(config, seed)
    raise ValueError(f"unknown mode {mode!r}, expected one of {list(MODES)}")


def watch(config: FarmConfig, mode: str, seed: int, scale: float | None = None) -> None:
    """Open a window and run the farm in `mode` until it is closed or Esc is pressed.

    When the round ends, the farm stops moving and the window keeps showing its last frame,
    with the HUD saying why, until it is closed.
    """
    from farm.render.assets import check_assets

    check_assets(config)  # fail before any window opens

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
        pygame.display.set_caption(f"Farm — {MODES[mode]} (seed {seed})")

        world = build_world(config, mode, seed)
        renderer = FrameRenderer(config, world.layout, load_assets(config))
        clock = pygame.time.Clock()

        while not handle_events(pygame, renderer):
            frame = renderer.render(world)
            if window_size == frame.get_size():
                screen.blit(frame, (0, 0))
            else:
                screen.blit(pygame.transform.smoothscale(frame, window_size), (0, 0))
            pygame.display.flip()
            clock.tick(config.world.ticks_per_second)
            if not world.round_over:
                world.step()
    finally:
        pygame.quit()


def snapshot(config: FarmConfig, mode: str, seed: int, ticks: int, out: Path) -> None:
    """Run the farm in `mode` for `ticks` ticks without a window and save the frame as a PNG.

    If the round ends first, the frame is the round's last tick.
    """
    from farm.render.assets import check_assets

    check_assets(config)
    os.environ["SDL_VIDEODRIVER"] = "dummy"

    import pygame

    from farm.render.assets import load_assets
    from farm.render.frame import FrameRenderer

    world = build_world(config, mode, seed)
    for _ in range(ticks):
        if world.round_over:
            break
        world.step()

    pygame.display.init()
    try:
        pygame.display.set_mode((1, 1))
        frame = FrameRenderer(config, world.layout, load_assets(config)).render(world)
        out.parent.mkdir(parents=True, exist_ok=True)
        pygame.image.save(frame, out)
    finally:
        pygame.quit()


def handle_events(pygame, renderer) -> bool:
    """Handle pending window events. Returns True when the user asked to quit.

    Esc or closing the window quits; `g` shows or hides the energy gauges.
    """
    quit_requested = False
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            quit_requested = True
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                quit_requested = True
            elif event.key == pygame.K_g:
                renderer.show_gauges = not renderer.show_gauges
    return quit_requested
