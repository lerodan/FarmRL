"""Application loops: the watch window and headless snapshots.

Both play a `Replay` (see `farm.replay`): the empty farm, random brains, or a round from a
training run. The window adds playback controls: pause, speed, restart, which species'
critter is highlighted, and whether its brain view is shown. The brain view goes in a side
panel to the right of the frame when the desktop has room for it, else over the frame's
bottom-right corner.
"""

import math
import os
from dataclasses import dataclass, field, replace
from pathlib import Path

from farm.render.frame import PANEL_WIDTH, Overlay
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


@dataclass(frozen=True)
class WindowLayout:
    """The watch window: the scale of everything in it, whether it holds the brain view's
    side panel to the right of the frame, and its size on screen."""

    scale: float
    panel: bool
    size: tuple[int, int]


def window_layout(
    desktop: tuple[int, int], frame: tuple[int, int], scale: float | None, brain: bool
) -> WindowLayout:
    """Lay out the watch window on `desktop` for a frame of size `frame`.

    The scale is `scale`, or else the largest that fits the frame (`fit_scale`). With the
    brain view on, the window holds the side panel if the frame and the panel fit the desktop
    at that scale, so the panel never makes the field smaller.
    """
    (desktop_w, desktop_h), (frame_w, frame_h) = desktop, frame
    wide_w = frame_w + PANEL_WIDTH
    if scale is None:
        scale = fit_scale(desktop_w, desktop_h, frame_w, frame_h)
        panel = brain and fit_scale(desktop_w, desktop_h, wide_w, frame_h) >= scale
    else:
        panel = brain and wide_w * scale <= desktop_w
    width = wide_w if panel else frame_w
    return WindowLayout(scale, panel, (round(width * scale), round(frame_h * scale)))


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
    brain: bool = False
    """Whether the highlighted critter's brain view is shown. A restart keeps it."""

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
    """What the frame adds to the world: label, stars, highlight, brain view and playback
    state."""
    critters = world.critters is not None
    return Overlay(
        label=replay.label,
        elite=replay.elite if critters else None,
        highlight=highlight_row(world, replay, playback.species),
        paused=playback.paused,
        speed=playback.speed,
        brain=playback.brain,
        rank=replay.rank if critters else None,
    )


def species_count(replay: Replay) -> int:
    return 0 if replay.genomes is None else len(replay.config.critters.names)


def watch(replay: Replay, scale: float | None = None, brain: bool = False) -> None:
    """Open a window and play `replay` until the window is closed or Esc is pressed.

    When the round ends, the farm stops moving and the window keeps showing its last frame,
    with the HUD saying why, until it is closed; `r` starts the round again. With `brain`,
    the brain view is on from the start; the window is laid out by `window_layout` once,
    when it opens, and keeps its size when `b` hides or shows the view.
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
        desktop = pygame.display.get_desktop_sizes()[0]
        layout = window_layout(desktop, (frame_w, frame_h), scale, brain)
        screen = pygame.display.set_mode(layout.size)
        pygame.display.set_caption(replay.caption)
        canvas_size = (frame_w + (PANEL_WIDTH if layout.panel else 0), frame_h)
        canvas = screen if layout.size == canvas_size else pygame.Surface(canvas_size)

        world = replay.new_world()
        renderer = FrameRenderer(config, world.layout, load_assets(config))
        playback = Playback(species_count(replay), brain=brain)
        clock = pygame.time.Clock()

        while not handle_events(pygame, renderer, playback):
            if playback.restart:
                world = replay.new_world()
                playback.restart = False
            ticks, fps = playback.frame_plan(config.world.ticks_per_second)
            if playback.paused:  # nothing to play: answer keys at the full frame rate
                fps = config.world.ticks_per_second
            shown = overlay(replay, world, playback)
            corner = shown.brain and not layout.panel
            canvas.blit(renderer.render(world, replace(shown, brain=corner)), (0, 0))
            if layout.panel:
                canvas.blit(renderer.render_panel(world, shown), (frame_w, 0))
            if canvas is not screen:
                screen.blit(pygame.transform.smoothscale(canvas, layout.size), (0, 0))
            pygame.display.flip()
            clock.tick(fps)
            if not playback.paused:
                advance(world, ticks)
    finally:
        pygame.quit()


def snapshot(replay: Replay, ticks: int, out: Path, brain: bool = False) -> None:
    """Play `replay` for `ticks` ticks without a window and save the frame as a PNG.

    If the round ends first, the frame is the round's last tick. The frame is what the
    window would show at that tick at the start: stars, and the first species highlighted.
    With `brain`, the highlighted critter's brain view is drawn in the frame's bottom-right
    corner, never in a side panel: the PNG is always one frame.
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
        playback = Playback(species_count(replay), brain=brain)
        frame = renderer.render(world, overlay(replay, world, playback))
        out.parent.mkdir(parents=True, exist_ok=True)
        pygame.image.save(frame, out)
    finally:
        pygame.quit()


def handle_events(pygame, renderer, playback: Playback) -> bool:
    """Handle pending window events. Returns True when the user asked to quit.

    Esc or closing the window quits; `g` shows or hides the energy gauges; space pauses and
    resumes; `+` (or `=`) and `-` change the speed; `h` highlights the next species; `b`
    shows or hides the brain view; `r` restarts the round.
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
            elif key == pygame.K_b:
                playback.brain = not playback.brain
            elif key == pygame.K_r:
                playback.restart = True
    return quit_requested
