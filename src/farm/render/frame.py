"""Draw one full-resolution frame of the world.

The window, snapshots and (in S8) the video recorder all use this, so they show the
same pixels. Layers, bottom to top: background, apples, critters with their heading
markers, foxes, the critters' energy gauges, HUD.
"""

from collections.abc import Sequence

import numpy as np
import pygame

from farm.config import FarmConfig
from farm.render.assets import Assets
from farm.render.background import render_background
from farm.sim.critters import Critters
from farm.sim.layout import FarmLayout
from farm.sim.world import World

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


def hud_text(
    tick: int,
    seconds: float,
    apple_count: int,
    apple_cap: int,
    alive: Sequence[tuple[str, int]] = (),
    deaths: Sequence[tuple[str, int]] = (),
    end: str | None = None,
) -> str:
    """The HUD line.

    When the world has critters, `alive` lists (species, critters alive) and `deaths`
    lists (cause, critters dead of it). `end` says why the round ended, once it has.
    """
    text = f"tick {tick} · {seconds:.1f} s · apples {apple_count}/{apple_cap}"
    counts = [f" · {name} {count}" for name, count in (*alive, *deaths)]
    over = [f" · round over: {end}"] if end else []
    return "".join([text, *counts, *over])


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
        self.show_gauges = True
        """Whether energy gauges are drawn above the critters."""

    def render(self, world: World) -> pygame.Surface:
        """Draw the world at its current tick. The returned surface is reused by the next call."""
        self.frame.blit(self.background, (0, 0))
        draw_apples(self.frame, world.apple_positions(), self.assets.apple)
        alive, deaths = (), ()
        if world.critters is not None:
            draw_critters(self.frame, world.critters, self.assets.critters)
            draw_foxes(self.frame, world.foxes.pos, self.assets.fox)
            if self.show_gauges:
                draw_gauges(self.frame, world.critters)
            alive = world.critters.alive_by_species()
            deaths = world.critters.deaths_by_cause()
        text = hud_text(
            world.tick,
            world.seconds,
            world.apple_count,
            world.config.apples.max_count,
            alive,
            deaths,
            world.end_reason.text if world.round_over else None,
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


def draw_hud(surface: pygame.Surface, font: pygame.font.Font, text: str) -> None:
    label = font.render(text, True, HUD_TEXT_COLOR)
    box = pygame.Surface(
        (label.get_width() + 2 * HUD_PADDING, label.get_height() + 2 * HUD_PADDING),
        pygame.SRCALPHA,
    )
    box.fill(HUD_BACKGROUND)
    box.blit(label, (HUD_PADDING, HUD_PADDING))
    surface.blit(box, box.get_rect(midtop=(surface.get_width() // 2, HUD_TOP)))
