"""Draw one full-resolution frame of the world.

The window, snapshots and (in S8) the video recorder all use this, so they show the
same pixels. Layers, bottom to top: background, apples, critters with their heading
markers, foxes, the highlighted critter's ring and sensor lines, the critters' energy
gauges, the stars over the elites, HUD.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np
import pygame

from farm.config import FarmConfig
from farm.render.assets import Assets
from farm.render.background import render_background
from farm.sim.critters import Critters
from farm.sim.layout import FarmLayout
from farm.sim.world import EndReason, World

HUD_TOP = 3
"""The HUD sits centered in the strip above the top wall, so it hides no corner opening."""
HUD_PADDING = 6
HUD_BACKGROUND = (20, 20, 20, 170)
HUD_TEXT_COLOR = (245, 245, 245)

MARKER_COLOR = (35, 35, 35)
MARKER_REACH = 5
"""How far the heading marker's tip sticks out past the body edge."""
MARKER_DEPTH = 7
MARKER_HALF_WIDTH = 4

GAUGE_WIDTH = 24
GAUGE_HEIGHT = 4
GAUGE_GAP = 3
"""Space between the top of the body and the bottom of the gauge."""
GAUGE_BACKGROUND = (20, 20, 20, 150)
GAUGE_ALPHA = 230
GAUGE_EMPTY = (215, 48, 39)
GAUGE_HALF = (250, 200, 50)
GAUGE_FULL = (40, 170, 70)

STAR_SIZE = 20
"""Width of the star over an elite's head."""
STAR_GAP = 2
"""Space between the top of the gauge's slot and the bottom of the star."""
STAR_COLOR = (255, 205, 40)
STAR_OUTLINE = (90, 60, 0)

RING_GAP = 6
"""How far the highlight ring sits outside the critter's body."""
RING_WIDTH = 3
RING_COLOR = (225, 30, 200)
"""Magenta: no sensor line uses it, and it stands out on the pale ground and on the sprites."""

LINE_WIDTH = 2
LINE_COLORS = {
    "apple": (225, 50, 50),
    "fox_1": (255, 140, 0),
    "fox_2": (255, 140, 0),
    "fence": (70, 70, 70),
    "neighbor": (60, 200, 255),
}
"""Sensor line colors by target kind: the two foxes share one color."""
LINE_WIDTHS = {"fox_2": 1}
"""Thinner lines; every other kind is `LINE_WIDTH` wide."""


@dataclass(frozen=True, eq=False)
class Overlay:
    """What a watch window or a snapshot adds to the frame of a world.

    Without an overlay, a frame shows no stars, no highlight and no playback state.
    """

    label: str | None = None
    """What is playing, first in the HUD: `gen 25`, `gen 25 (ok)`, `best mix`."""
    elite: np.ndarray | None = None
    """Which critters (rows) wear a star."""
    highlight: int | None = None
    """The row of the highlighted critter, which gets a ring and sensor lines."""
    paused: bool = False
    speed: float = 1.0


def hud_text(
    tick: int,
    seconds: float,
    apple_count: int,
    apple_cap: int,
    alive: Sequence[tuple[str, int]] = (),
    deaths: Sequence[tuple[str, int]] = (),
    end: str | None = None,
    label: str | None = None,
    paused: bool = False,
    speed: float = 1.0,
) -> str:
    """The HUD line.

    When the world has critters, `alive` lists (species, critters alive) and `deaths`
    lists (cause, critters dead of it). `end` says why the round ended, once it has.
    `label` says what is playing and comes first; `paused` and a speed other than 1 come
    last.
    """
    first = [f"{label} · "] if label else []
    text = f"tick {tick} · {seconds:.1f} s · apples {apple_count}/{apple_cap}"
    counts = [f" · {name} {count}" for name, count in (*alive, *deaths)]
    over = [f" · round over: {end}"] if end else []
    playback = ([" · paused"] if paused else []) + ([f" · ×{speed:g}"] if speed != 1 else [])
    return "".join([*first, text, *counts, *over, *playback])


def gauge_color(fraction: float) -> tuple[int, int, int]:
    """Red when empty, yellow at half, green when full."""
    f = min(max(fraction, 0.0), 1.0)
    low, high, t = (
        (GAUGE_EMPTY, GAUGE_HALF, 2 * f) if f < 0.5 else (GAUGE_HALF, GAUGE_FULL, 2 * f - 1)
    )
    return tuple(round(a + (b - a) * t) for a, b in zip(low, high, strict=True))


def gauge_fill(fraction: float) -> int:
    """Width in pixels of the filled part of a gauge."""
    return round(GAUGE_WIDTH * min(max(fraction, 0.0), 1.0))


class FrameRenderer:
    """Holds the pre-rendered background and draws frames on top of it."""

    def __init__(self, config: FarmConfig, layout: FarmLayout, assets: Assets) -> None:
        if not pygame.font.get_init():
            pygame.font.init()
        self.assets = assets
        self.radius = config.critters.radius
        self.background = render_background(layout, assets, config.render)
        self.frame = self.background.copy()
        self.font = pygame.font.Font(None, config.render.hud_font_size)
        self.star = make_star(STAR_SIZE)
        self.show_gauges = True
        """Whether energy gauges are drawn above the critters."""

    def render(self, world: World, overlay: Overlay | None = None) -> pygame.Surface:
        """Draw the world at its current tick. The returned surface is reused by the next call."""
        overlay = overlay or Overlay()
        self.frame.blit(self.background, (0, 0))
        draw_apples(self.frame, world.apple_positions(), self.assets.apple)
        alive, deaths = (), ()
        c = world.critters
        if c is not None:
            draw_critters(self.frame, c, self.assets.critters)
            draw_foxes(self.frame, world.foxes.pos, self.assets.fox)
            row = overlay.highlight
            if row is not None and c.alive[row]:
                draw_highlight(self.frame, c.pos[row], c.radius)
                draw_sensor_lines(self.frame, c.pos[row], world.sensed_targets(row))
            if self.show_gauges:
                draw_gauges(self.frame, c)
            if overlay.elite is not None:
                draw_stars(self.frame, c, overlay.elite, self.star)
            alive = c.alive_by_species()
            deaths = c.deaths_by_cause()
        text = hud_text(
            world.tick,
            world.seconds,
            world.apple_count,
            world.config.apples.max_count,
            alive,
            deaths,
            end_text(world),
            label=overlay.label,
            paused=overlay.paused,
            speed=overlay.speed,
        )
        draw_hud(self.frame, self.font, text)
        return self.frame


def draw_apples(
    surface: pygame.Surface, positions: np.ndarray, sprite: pygame.Surface
) -> list[pygame.Rect]:
    """Draw one apple sprite centered on each position; return the rectangles drawn."""
    return _draw_centered(surface, positions, sprite)


def draw_critters(
    surface: pygame.Surface, critters: Critters, sprites: Sequence[pygame.Surface]
) -> list[tuple[int, pygame.Rect]]:
    """Draw each living critter upright with a heading marker; return (species, rect) pairs.

    The sprites are front-facing faces, so they are never rotated; the marker on the edge of
    the body shows where the critter is heading.
    """
    rows = np.flatnonzero(critters.alive)
    drawn = []
    for k in rows:
        x, y = critters.pos[k]
        species = int(critters.species[k])
        sprite = sprites[species]
        rect = sprite.get_rect(center=(round(x), round(y)))
        surface.blit(sprite, rect)
        drawn.append((species, rect))
        _draw_marker(surface, x, y, critters.heading[k], critters.radius)
    return drawn


def _draw_marker(surface: pygame.Surface, x: float, y: float, heading: float, radius: float):
    ux, uy = np.cos(heading), np.sin(heading)
    tip = radius + MARKER_REACH
    base = tip - MARKER_DEPTH
    points = [
        (x + ux * tip, y + uy * tip),
        (x + ux * base - uy * MARKER_HALF_WIDTH, y + uy * base + ux * MARKER_HALF_WIDTH),
        (x + ux * base + uy * MARKER_HALF_WIDTH, y + uy * base - ux * MARKER_HALF_WIDTH),
    ]
    pygame.draw.polygon(surface, MARKER_COLOR, points)


def end_text(world: World) -> str | None:
    """Why the round is over, as the HUD says it; None while it goes on."""
    if not world.round_over:
        return None
    if world.end_reason is EndReason.FEW_LEFT and not world.critters.alive.any():
        return "no critters left"
    return world.end_reason.text


def draw_foxes(
    surface: pygame.Surface, positions: np.ndarray, sprite: pygame.Surface
) -> list[pygame.Rect]:
    """Draw each fox upright, centered on its position; return the rectangles drawn.

    Foxes are drawn wherever they are, waiting in an opening or inside, with no heading
    marker and no gauge.
    """
    return _draw_centered(surface, positions, sprite)


def _draw_centered(
    surface: pygame.Surface, positions: np.ndarray, sprite: pygame.Surface
) -> list[pygame.Rect]:
    rects = [sprite.get_rect(center=(round(x), round(y))) for x, y in positions]
    surface.blits([(sprite, rect) for rect in rects], doreturn=False)
    return rects


def gauge_rect(x: float, y: float, radius: float) -> pygame.Rect:
    """Where the gauge of a critter centered at (x, y) is drawn."""
    rect = pygame.Rect(0, 0, GAUGE_WIDTH, GAUGE_HEIGHT)
    rect.midbottom = (round(x), round(y - radius - GAUGE_GAP))
    return rect


def draw_gauges(surface: pygame.Surface, critters: Critters) -> None:
    """A small translucent energy bar above each living critter."""
    bar = pygame.Surface((GAUGE_WIDTH, GAUGE_HEIGHT), pygame.SRCALPHA)
    fractions = critters.energy_fraction
    for k in np.flatnonzero(critters.alive):
        fraction = float(fractions[k])
        bar.fill(GAUGE_BACKGROUND)
        bar.fill((*gauge_color(fraction), GAUGE_ALPHA), (0, 0, gauge_fill(fraction), GAUGE_HEIGHT))
        x, y = critters.pos[k]
        surface.blit(bar, gauge_rect(x, y, critters.radius))


def make_star(size: int) -> pygame.Surface:
    """A five-pointed gold star with a dark outline, `size` pixels wide, on a clear surface."""
    star = pygame.Surface((size, size), pygame.SRCALPHA)
    center, outer = size / 2, size / 2 - 0.5
    inner = outer * 0.45
    points = []
    for k in range(10):
        r = outer if k % 2 == 0 else inner
        angle = -math.pi / 2 + k * math.pi / 5  # first point straight up
        points.append((center + r * math.cos(angle), center + 0.5 + r * math.sin(angle)))
    pygame.draw.polygon(star, STAR_COLOR, points)
    pygame.draw.polygon(star, STAR_OUTLINE, points, 1)
    return star


def star_rect(x: float, y: float, radius: float, sprite: pygame.Surface) -> pygame.Rect:
    """Where the star of a critter centered at (x, y) is drawn: just above its gauge's slot,
    whether or not gauges are shown."""
    rect = sprite.get_rect()
    rect.midbottom = (round(x), gauge_rect(x, y, radius).top - STAR_GAP)
    return rect


def draw_stars(
    surface: pygame.Surface, critters: Critters, elite: np.ndarray, sprite: pygame.Surface
) -> list[pygame.Rect]:
    """A star over the head of each living elite; return the rectangles drawn."""
    rows = np.flatnonzero(np.asarray(elite, dtype=bool) & critters.alive)
    rects = [star_rect(*critters.pos[k], critters.radius, sprite) for k in rows]
    surface.blits([(sprite, rect) for rect in rects], doreturn=False)
    return rects


def draw_highlight(surface: pygame.Surface, pos: Sequence[float], radius: float) -> pygame.Rect:
    """A ring around the highlighted critter."""
    center = (round(pos[0]), round(pos[1]))
    return pygame.draw.circle(surface, RING_COLOR, center, radius + RING_GAP, RING_WIDTH)


def draw_sensor_lines(
    surface: pygame.Surface,
    pos: Sequence[float],
    targets: Mapping[str, tuple[float, float] | None],
) -> list[tuple[str, tuple[int, int], tuple[int, int]]]:
    """A line from the critter at `pos` to each target its sensors read; none for an absent
    target. Longer lines are drawn first, so a near target's line stays visible where two
    lines overlap. Returns (kind, start, end) for each line drawn, in drawing order."""
    start = (round(pos[0]), round(pos[1]))
    present = [(kind, point) for kind, point in targets.items() if point is not None]
    present.sort(key=lambda item: -math.dist(pos, item[1]))
    drawn = []
    for kind, point in present:
        end = (round(point[0]), round(point[1]))
        pygame.draw.line(surface, LINE_COLORS[kind], start, end, LINE_WIDTHS.get(kind, LINE_WIDTH))
        drawn.append((kind, start, end))
    return drawn


def draw_hud(surface: pygame.Surface, font: pygame.font.Font, text: str) -> None:
    label = font.render(text, True, HUD_TEXT_COLOR)
    box = pygame.Surface(
        (label.get_width() + 2 * HUD_PADDING, label.get_height() + 2 * HUD_PADDING),
        pygame.SRCALPHA,
    )
    box.fill(HUD_BACKGROUND)
    box.blit(label, (HUD_PADDING, HUD_PADDING))
    surface.blit(box, box.get_rect(midtop=(surface.get_width() // 2, HUD_TOP)))
