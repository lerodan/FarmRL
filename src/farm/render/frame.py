"""Draw one full-resolution frame of the world.

The window, snapshots and (in S8) the video recorder all use this, so they show the
same pixels. Layers, bottom to top: background (lawn, dirt courtyard, fence, the gate's
posts), the gate's leaves, apples, critters with their heading markers, foxes (each kind
over its own shadows), the highlighted critter's ring and sensor lines, the critters'
energy gauges, the stars over the elites, HUD, and the highlighted critter's brain view in
the bottom-right corner when asked for. The watch window's side panel, which shows the brain
view beside the frame instead, is drawn by `FrameRenderer.render_panel`.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np
import pygame

from farm.config import FarmConfig
from farm.neuro.brain import Weights
from farm.render.assets import Assets
from farm.render.background import gate_rect, render_background, vignette
from farm.render.brain_view import (
    BACKGROUND,
    MUTED_TEXT_COLOR,
    NEUTRAL,
    OVERLAY_ALPHA,
    BrainDrawing,
    BrainPainter,
)
from farm.render.gate import GateLeaves, gate_arrivals, gate_openness
from farm.render.style import LINE_COLORS, gauge_color, make_star
from farm.sim.critters import Critters
from farm.sim.layout import FarmLayout
from farm.sim.world import EndReason, World

HUD_TOP = 4
"""The HUD pill sits centered over the top fence, away from the gate and the corners."""
HUD_PADDING = (14, 7)
HUD_BACKGROUND = (28, 32, 24, 185)
HUD_TEXT_COLOR = (250, 248, 240)

SHADOW_COLOR = (25, 35, 15)
SHADOW_PADDING = 6
SHADOW_BLUR = 3
SHADOW_ALPHA = {"apple": 60, "critter": 70, "fox": 80}
APPLE_SHADOW_DROP = 0.42
"""How far below an apple's center its shadow is, in sprite heights."""
BODY_SHADOW_DROP = 0.8
"""How far below a critter's or a fox's center its shadow is, in body radii."""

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

STAR_SIZE = 20
"""Width of the star over an elite's head."""
STAR_GAP = 2
"""Space between the top of the gauge's slot and the bottom of the star."""

RING_GAP = 6
"""How far the highlight ring sits outside the critter's body."""
RING_WIDTH = 3
RING_COLOR = (225, 30, 200)
"""Magenta: no sensor line uses it, and it stands out on the lawn, the dirt and the sprites."""

BRAIN_OVERLAY_SIZE = (640, 400)
"""The brain view's corner overlay, in frame pixels."""
BRAIN_OVERLAY_MARGIN = 12
"""Space between the corner overlay and the frame's bottom and right edges."""
PANEL_WIDTH = 760
"""The side panel beside the frame in the watch window, as tall as the frame."""
PANEL_NOTE_SIZE = 30
NO_HIGHLIGHT_NOTE = "no critter highlighted (h)"
HIDDEN_NOTE = "brain view hidden (b)"

LINE_WIDTH = 2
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
    brain: bool = False
    """Whether the brain view of the highlighted critter is shown: in the frame's corner by
    `render`, in the panel by `render_panel`."""
    rank: np.ndarray | None = None
    """Each critter's position in its species' rank order, 0 first, for the brain view."""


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


def gauge_fill(fraction: float) -> int:
    """Width in pixels of the filled part of a gauge."""
    return round(GAUGE_WIDTH * min(max(fraction, 0.0), 1.0))


@dataclass(frozen=True)
class Shadow:
    """A soft shadow, drawn centered `drop` pixels below each sprite of one kind."""

    sprite: pygame.Surface
    drop: float


def make_shadow(width: float, alpha: int, drop: float) -> Shadow:
    """A blurred dark ellipse 0.85 x `width` wide, flatter than it is wide."""
    w, h = round(0.85 * width), max(4, round(0.30 * width))
    surface = pygame.Surface((w + 2 * SHADOW_PADDING, h + 2 * SHADOW_PADDING), pygame.SRCALPHA)
    pygame.draw.ellipse(surface, (*SHADOW_COLOR, alpha), (SHADOW_PADDING, SHADOW_PADDING, w, h))
    return Shadow(pygame.transform.gaussian_blur(surface, SHADOW_BLUR), drop)


class FrameRenderer:
    """Holds the pre-rendered background and draws frames on top of it."""

    def __init__(self, config: FarmConfig, layout: FarmLayout, assets: Assets) -> None:
        if not pygame.font.get_init():
            pygame.font.init()
        self.assets = assets
        self.radius = config.critters.radius
        self.background = render_background(layout, assets, config.render, config.foxes.entry)
        self.frame = self.background.copy()
        self.gate = gate_rect(layout, assets.fence.get_height(), assets.gate.get_size())
        """Where the gate is drawn."""
        shade = vignette(*self.gate.center, self.background.get_size())
        self.leaves = GateLeaves(assets.gate, float(shade))
        apple = assets.apple
        sizes = {
            "apple": (apple.get_width(), APPLE_SHADOW_DROP * apple.get_height()),
            "critter": (2 * self.radius, BODY_SHADOW_DROP * self.radius),
            "fox": (2 * config.foxes.radius, BODY_SHADOW_DROP * config.foxes.radius),
        }
        self.shadows = {
            kind: make_shadow(width, SHADOW_ALPHA[kind], drop)
            for kind, (width, drop) in sizes.items()
        }
        """One shadow per kind of sprite, drawn under its sprites."""
        self.font = pygame.font.Font(None, config.render.hud_font_size)
        self.star = make_star(STAR_SIZE)
        self.show_gauges = True
        """Whether energy gauges are drawn above the critters."""
        self.show_hud = True
        """Whether the HUD is drawn: off in the cells of a grid video, too small to read."""
        self.brain = BrainPainter()
        self.brain_drawing: BrainDrawing | None = None
        """The brain view drawn by the last call of `render` or `render_panel`, or None."""
        self.panel = pygame.Surface((PANEL_WIDTH, config.world.height))
        self.panel_note: str | None = None
        """The note the last panel shows instead of the brain view, or None."""
        self.note_font = pygame.font.Font(None, PANEL_NOTE_SIZE)

    def render(self, world: World, overlay: Overlay | None = None) -> pygame.Surface:
        """Draw the world at its current tick. The returned surface is reused by the next call."""
        overlay = overlay or Overlay()
        self.frame.blit(self.background, (0, 0))
        self.leaves.draw(self.frame, self.gate, self.gate_openness(world))
        apples = world.apple_positions()
        draw_shadows(self.frame, apples, self.shadows["apple"])
        draw_apples(self.frame, apples, self.assets.apple)
        alive, deaths = (), ()
        c = world.critters
        if c is not None:
            draw_shadows(self.frame, c.pos[c.alive], self.shadows["critter"])
            draw_critters(self.frame, c, self.assets.critters)
            draw_shadows(self.frame, world.foxes.pos, self.shadows["fox"])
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
        if self.show_hud:
            draw_hud(self.frame, self.font, text)
        self.brain_drawing = None
        if overlay.brain:
            rect = brain_overlay_rect(self.frame.get_size())
            self.brain_drawing = self.draw_brain(self.frame, rect, world, overlay, OVERLAY_ALPHA)
        return self.frame

    @staticmethod
    def gate_openness(world: World) -> float:
        """How open the gate is in `world` at its current tick: closed on the empty farm."""
        if world.foxes is None:
            return 0.0
        return gate_openness(world.tick, gate_arrivals(world.config, world.tick))

    def render_panel(self, world: World, overlay: Overlay) -> pygame.Surface:
        """The side panel at the world's current tick: the highlighted critter's brain view, or
        a note when the view is hidden or no critter is highlighted. The returned surface is
        reused by the next call."""
        panel = self.panel
        panel.fill(BACKGROUND)
        pygame.draw.line(panel, NEUTRAL, (0, 0), (0, panel.get_height()))
        self.brain_drawing, self.panel_note = None, None
        if overlay.brain:
            self.brain_drawing = self.draw_brain(panel, panel.get_rect(), world, overlay, 255)
            if self.brain_drawing is None:
                self.panel_note = NO_HIGHLIGHT_NOTE
        else:
            self.panel_note = HIDDEN_NOTE
        if self.panel_note:
            note = self.note_font.render(self.panel_note, True, MUTED_TEXT_COLOR)
            panel.blit(note, note.get_rect(center=panel.get_rect().center))
        return panel

    def draw_brain(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        world: World,
        overlay: Overlay,
        opacity: int,
    ) -> BrainDrawing | None:
        """Draw the brain view of the highlighted critter into `rect` of `surface`, with a
        background of `opacity`, if a critter is highlighted and alive; return what was drawn,
        or None. Videos call it on their own canvas, after scaling the field."""
        c, row = world.critters, overlay.highlight
        if c is None or row is None or not c.alive[row]:
            return None
        if overlay.rank is not None:
            rank = int(overlay.rank[row])
        else:  # no rank order: genome order within the species
            rank = int(np.count_nonzero(c.species[:row] == c.species[row]))
        elite = overlay.elite is not None and bool(overlay.elite[row])
        return self.brain.draw(
            surface,
            rect,
            world.brain_activity(row),
            Weights(*(w[row : row + 1] for w in c.weights)),
            c.names[c.species[row]],
            rank,
            elite,
            opacity,
        )


def brain_overlay_rect(frame_size: tuple[int, int]) -> pygame.Rect:
    """Where the brain view's corner overlay goes in a frame of `frame_size`."""
    rect = pygame.Rect((0, 0), BRAIN_OVERLAY_SIZE)
    rect.bottomright = (frame_size[0] - BRAIN_OVERLAY_MARGIN, frame_size[1] - BRAIN_OVERLAY_MARGIN)
    return rect


def draw_shadows(
    surface: pygame.Surface, positions: np.ndarray, shadow: Shadow
) -> list[pygame.Rect]:
    """Draw `shadow` under each position; return the rectangles drawn."""
    return _draw_centered(surface, np.asarray(positions) + (0.0, shadow.drop), shadow.sprite)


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

    Foxes are drawn wherever they are, standing in an opening or inside, from the tick they
    arrive, with no heading marker and no gauge.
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
    """The HUD line in a dark, rounded pill at the top center of the frame."""
    label = font.render(text, True, HUD_TEXT_COLOR)
    pad_x, pad_y = HUD_PADDING
    box = pygame.Surface(
        (label.get_width() + 2 * pad_x, label.get_height() + 2 * pad_y), pygame.SRCALPHA
    )
    pygame.draw.rect(box, HUD_BACKGROUND, box.get_rect(), border_radius=box.get_height() // 2)
    box.blit(label, (pad_x, pad_y))
    surface.blit(box, box.get_rect(midtop=(surface.get_width() // 2, HUD_TOP)))
