"""Application loops: the watch window and headless snapshots.

Both play a `Replay` (see `farm.replay`): the empty farm, random brains, or a round from a
training run. The window adds playback controls: pause, speed, restart, and which species'
critter is highlighted.
"""

import math
import os
from dataclasses import dataclass, field
from pathlib import Path

from farm.render.frame import Overlay
from farm.replay import Replay, highlight_row
from farm.sim.world import World

SCREEN_RESERVE = 0.10
"""Fraction of the desktop height left free for the menu bar and the window title bar."""

SPEEDS = (0.25, 0.5, 1.0, 2.0, 4.0, 8.0)
"""Playback speeds; 1.0 plays the simulation's ticks per second in real time."""


def fit_scale(desktop_w: int, desktop_h: int, frame_w: int, frame_h: int) -> float:
    """Largest scale, at most 1.0 and rounded down to 2 decimals, that fits the frame on screen."""
    usable_h = desktop_h * (1 - SCREEN_RESERVE)
    scale = min(1.0, desktop_w / frame_w, usable_h / frame_h)
    return math.floor(scale * 100) / 100


@dataclass
class Playback:
    """The state of playback in the watch window, changed by the keys."""

    species_count: int = 0
    """Species that can be highlighted; 0 for the empty farm."""
    paused: bool = False
    speed_index: int = SPEEDS.index(1.0)
    species: int | None = field(default=0)
    """The species whose critter is highlighted, or None when the highlight is off."""
    restart: bool = False
    """Set by `r`; the loop starts the round again and clears it."""

    def __post_init__(self) -> None:
        if self.species_count == 0:
            self.species = None

    @property
    def speed(self) -> float:
        return SPEEDS[self.speed_index]

    def faster(self) -> None:
        self.speed_index = min(self.speed_index + 1, len(SPEEDS) - 1)

    def slower(self) -> None:
        self.speed_index = max(self.speed_index - 1, 0)

    def next_species(self) -> None:
        """Highlight the next species; after the last one, nothing; then the first again."""
        if self.species_count == 0:
            return
        if self.species is None:
            self.species = 0
        elif self.species + 1 < self.species_count:
            self.species += 1
        else:
            self.species = None

    def frame_plan(self, ticks_per_second: int) -> tuple[int, float]:
        """(ticks per frame, frames per second) for the current speed.

        At x1 and faster, frames come at the simulation's rate and each plays `speed` ticks;
        slower, each frame plays one tick and frames come less often. Every speed plays the
        same ticks: only how many happen per second of real time changes.
        """
        if self.speed >= 1:
            return int(self.speed), float(ticks_per_second)
        return 1, ticks_per_second * self.speed


def advance(world: World, ticks: int) -> None:
    """Step the world up to `ticks` times, stopping when the round ends."""
    for _ in range(ticks):
        if world.round_over:
            return
        world.step()


def overlay(replay: Replay, world: World, playback: Playback) -> Overlay:
    """What the frame adds to the world: label, stars, highlight and playback state."""
    return Overlay(
        label=replay.label,
        elite=replay.elite if world.critters is not None else None,
        highlight=highlight_row(world, replay, playback.species),
        paused=playback.paused,
        speed=playback.speed,
    )


def species_count(replay: Replay) -> int:
    return 0 if replay.genomes is None else len(replay.config.critters.names)


def watch(replay: Replay, scale: float | None = None) -> None:
    """Open a window and play `replay` until the window is closed or Esc is pressed.

    When the round ends, the farm stops moving and the window keeps showing its last frame,
    with the HUD saying why, until it is closed; `r` starts the round again.
    """
    from farm.render.assets import check_assets

    config = replay.config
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
        pygame.display.set_caption(replay.caption)

        world = replay.new_world()
        renderer = FrameRenderer(config, world.layout, load_assets(config))
        playback = Playback(species_count(replay))
        clock = pygame.time.Clock()

        while not handle_events(pygame, renderer, playback):
            if playback.restart:
                world = replay.new_world()
                playback.restart = False
            ticks, fps = playback.frame_plan(config.world.ticks_per_second)
            if playback.paused:  # nothing to play: answer keys at the full frame rate
                fps = config.world.ticks_per_second
            frame = renderer.render(world, overlay(replay, world, playback))
            if window_size == frame.get_size():
                screen.blit(frame, (0, 0))
            else:
                screen.blit(pygame.transform.smoothscale(frame, window_size), (0, 0))
            pygame.display.flip()
            clock.tick(fps)
            if not playback.paused:
                advance(world, ticks)
    finally:
        pygame.quit()


def snapshot(replay: Replay, ticks: int, out: Path) -> None:
    """Play `replay` for `ticks` ticks without a window and save the frame as a PNG.

    If the round ends first, the frame is the round's last tick. The frame is what the
    window would show at that tick at the start: stars, and the first species highlighted.
    """
    from farm.render.assets import check_assets

    check_assets(replay.config)
    os.environ["SDL_VIDEODRIVER"] = "dummy"

    import pygame

    from farm.render.assets import load_assets
    from farm.render.frame import FrameRenderer

    world = replay.new_world()
    advance(world, ticks)

    pygame.display.init()
    try:
        pygame.display.set_mode((1, 1))
        renderer = FrameRenderer(replay.config, world.layout, load_assets(replay.config))
        frame = renderer.render(world, overlay(replay, world, Playback(species_count(replay))))
        out.parent.mkdir(parents=True, exist_ok=True)
        pygame.image.save(frame, out)
    finally:
        pygame.quit()


def handle_events(pygame, renderer, playback: Playback) -> bool:
    """Handle pending window events. Returns True when the user asked to quit.

    Esc or closing the window quits; `g` shows or hides the energy gauges; space pauses and
    resumes; `+` (or `=`) and `-` change the speed; `h` highlights the next species; `r`
    restarts the round.
    """
    quit_requested = False
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            quit_requested = True
        elif event.type == pygame.KEYDOWN:
            key, char = event.key, getattr(event, "unicode", "")
            if key == pygame.K_ESCAPE:
                quit_requested = True
            elif key == pygame.K_g:
                renderer.show_gauges = not renderer.show_gauges
            elif key == pygame.K_SPACE:
                playback.paused = not playback.paused
            elif key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS) or char == "+":
                playback.faster()
            elif key in (pygame.K_MINUS, pygame.K_KP_MINUS) or char == "-":
                playback.slower()
            elif key == pygame.K_h:
                playback.next_species()
            elif key == pygame.K_r:
                playback.restart = True
    return quit_requested
