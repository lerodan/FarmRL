"""The brain view: a live diagram of one critter's neural network.

`BrainPainter.draw` puts the view into any rectangle of any surface: the watch window's side
panel, the corner overlay of a frame and, in S8, the videos. From the top: a header with the
critter's species, its rank and a star for an elite, then three columns, left to right:

    inputs   16 nodes, grouped by sensor: apple, fox 1, fox 2, fence and neighbor (sin, cos
             and proximity each, labeled by what they mean: left-right, behind-ahead and
             far-near), then energy; each group labeled next to a mark in the color of its
             sensor line in the field (energy: a small energy gauge)
    hidden   one node per hidden neuron
    outputs  turn, with its value and direction, and throttle, as a fraction of top speed

A line joins every input to every hidden node and every hidden node to every output, one per
weight. Node colors show activations and line colors the weights' signs, on one diverging
scale: blue for positive, red for negative, gray at 0. Thicker, more opaque lines are larger
weights. The scale was checked for color-blind readers against the view's dark background.
"""

from dataclasses import dataclass

import numpy as np
import pygame

from farm.neuro.brain import Weights
from farm.render.style import LINE_COLORS, gauge_color, make_star
from farm.sim.senses import ENERGY
from farm.sim.world import BrainActivity

POSITIVE = (0x33, 0x8C, 0xED)
"""Activation +1 and positive weights: blue."""
NEGATIVE = (0xEB, 0x62, 0x63)
"""Activation -1 and negative weights: red."""
NEUTRAL = (0x38, 0x38, 0x38)
"""Activation 0: gray."""
BACKGROUND = (0x19, 0x19, 0x19)
OVERLAY_ALPHA = 225
"""Opacity of the background of the corner overlay, through which the field stays visible."""
TEXT_COLOR = (0xEB, 0xEB, 0xEB)
MUTED_TEXT_COLOR = (0xA0, 0xA0, 0xA0)
NODE_OUTLINE = (0x8C, 0x8C, 0x8C)
"""A thin light ring around every node, so a node at 0 stays visible on the background."""

FULL_WEIGHT = 2.0
"""Weights of this magnitude or more get the widest, most opaque line."""
EDGE_ALPHA = (30, 230)
"""Line opacity from a weight of 0 to `FULL_WEIGHT`."""
MAX_EDGE_WIDTH = 4
"""Width of the widest line in the side panel; smaller views get thinner lines."""

GROUPS = (
    ("apple", "apple", 3),
    ("fox 1", "fox_1", 3),
    ("fox 2", "fox_2", 3),
    ("fence", "fence", 3),
    ("neighbor", "neighbor", 3),
    ("energy", None, 1),
)
"""Sensor groups in input order: label, target kind (its line color), inputs."""
ROW_LABELS = ("left-right", "behind-ahead", "far-near")
"""Each sensor's rows, sin, cos and proximity, named by what they mean, each from its
lowest value to its highest."""
GROUP_GAP = 0.6
"""Extra space between two sensor groups, in input rows."""

# Layout, as fractions of the view's width or height, or of the input row spacing.
PADDING = 0.03
HEADER_HEIGHT = (0.045, 22, 48)
"""Fraction of the height, then the smallest and largest header in pixels."""
MARK_WIDTH = 0.04
INPUT_X = 0.41
HIDDEN_X = 0.58
OUTPUT_X = 0.75
NODE_RADIUS = (0.3, 4, 15)
"""Fraction of the row spacing, then the smallest and largest radius in pixels."""
ROW_FONT = (0.5, 14, 22)
GROUP_FONT = (0.62, 17, 28)
EDGE_SPACING = 14
"""Input row spacing per pixel of the widest line."""


def node_color(a: float) -> tuple[int, int, int]:
    """The color of a node with activation `a`: gray at 0, toward blue at 1 and red at -1."""
    t = min(abs(float(a)), 1.0)
    pole = POSITIVE if a > 0 else NEGATIVE
    return tuple(round(n + (p - n) * t) for n, p in zip(NEUTRAL, pole, strict=True))


def edge_style(w: float, max_width: int = MAX_EDGE_WIDTH) -> tuple[tuple[int, int, int, int], int]:
    """(color with alpha, width) of the line of weight `w`: blue if positive, red if negative,
    wider and more opaque as |w| grows, up to `FULL_WEIGHT`."""
    t = min(abs(float(w)) / FULL_WEIGHT, 1.0)
    low, high = EDGE_ALPHA
    color = POSITIVE if w >= 0 else NEGATIVE
    return (*color, round(low + (high - low) * t)), round(1 + (max_width - 1) * t)


def output_texts(turn: float, throttle: float) -> tuple[str, str]:
    """The values shown next to the outputs: the turn, from -1 to 1, with its direction, and
    the throttle as the fraction of top speed, from 0 to 1. Both arguments are raw outputs."""
    value = round(float(turn), 2)
    direction = "right" if value > 0 else "left" if value < 0 else "straight"
    fraction = (float(throttle) + 1.0) / 2.0
    return f"{abs(value) if value == 0 else value:+.2f} {direction}", f"{fraction:.2f}"


def header_text(species: str, rank: int) -> str:
    """The header: species and rank, 1 first (`rank` counts from 0)."""
    return f"{species} · rank {rank + 1}"


def _clamp(value: float, low: float, high: float) -> float:
    return min(max(value, low), high)


def _sized(spec: tuple[float, int, int], base: float) -> int:
    fraction, low, high = spec
    return round(_clamp(fraction * base, low, high))


Point = tuple[int, int]


@dataclass(frozen=True)
class BrainLayout:
    """Where every part of the view goes, in the coordinates of the rectangle's surface."""

    rect: pygame.Rect
    header: pygame.Rect
    inputs: tuple[Point, ...]
    hidden: tuple[Point, ...]
    outputs: tuple[Point, ...]
    spacing: float
    """Vertical distance between two input rows of one group."""
    radius: int
    row_font: int
    group_font: int
    mark: pygame.Rect
    """Size of a group's color mark, and its left edge; centered on the group's rows."""
    group_label_x: int
    row_label_x: int
    """Where the row labels of the inputs end, on their right."""
    output_label_x: int

    @property
    def edge_width(self) -> int:
        """Width of the widest line."""
        return round(_clamp(self.spacing / EDGE_SPACING, 2, MAX_EDGE_WIDTH))


def input_units() -> list[float]:
    """Vertical position of each input, in rows, with gaps between sensor groups."""
    units = []
    for g, (_, _, count) in enumerate(GROUPS):
        start = len(units)
        units += [start + k + g * GROUP_GAP for k in range(count)]
    return units


def brain_layout(rect: pygame.Rect, hidden: int) -> BrainLayout:
    """The layout of a view of a network with `hidden` hidden neurons inside `rect`."""
    rect = pygame.Rect(rect)
    w, h = rect.size
    pad = round(PADDING * min(w, h) + 4)
    header_h = _sized(HEADER_HEIGHT, h)
    header = pygame.Rect(rect.left + pad, rect.top + pad, w - 2 * pad, header_h)
    top = header.bottom + pad // 2
    bottom = rect.bottom - pad
    units = input_units()
    spacing = (bottom - top) / (units[-1] + 1)
    ys = [top + spacing * (0.5 + u) for u in units]
    first, last = ys[0], ys[-1]

    def column(fraction: float) -> int:
        return round(rect.left + fraction * w)

    x_in, x_hidden, x_out = column(INPUT_X), column(HIDDEN_X), column(OUTPUT_X)
    hidden_ys = (
        [(first + last) / 2]
        if hidden == 1
        else [first + k * (last - first) / (hidden - 1) for k in range(hidden)]
    )
    output_ys = [first + (last - first) / 3, first + 2 * (last - first) / 3]
    radius = _sized(NODE_RADIUS, spacing)
    mark_w = round(MARK_WIDTH * w)
    mark = pygame.Rect(rect.left + pad, 0, mark_w, max(3, round(spacing * 0.14)))
    return BrainLayout(
        rect=rect,
        header=header,
        inputs=tuple((x_in, round(y)) for y in ys),
        hidden=tuple((x_hidden, round(y)) for y in hidden_ys),
        outputs=tuple((x_out, round(y)) for y in output_ys),
        spacing=spacing,
        radius=radius,
        row_font=_sized(ROW_FONT, spacing),
        group_font=_sized(GROUP_FONT, spacing),
        mark=mark,
        group_label_x=mark.right + round(0.4 * mark_w),
        row_label_x=x_in - radius - round(0.2 * spacing),
        output_label_x=x_out + radius + round(0.03 * w),
    )


def _draw_gauge(view: pygame.Surface, mark: pygame.Rect, fraction: float) -> None:
    """The energy input's mark: a small energy gauge, filled and colored as in the field."""
    gauge = mark.inflate(0, 4)
    pygame.draw.rect(view, NODE_OUTLINE, gauge, 1)
    inner = gauge.inflate(-2, -2)
    inner.width = round(inner.width * min(max(fraction, 0.0), 1.0))
    if inner.width:
        pygame.draw.rect(view, gauge_color(fraction), inner)


@dataclass(frozen=True)
class BrainDrawing:
    """What one call of `BrainPainter.draw` drew, for tests and callers."""

    layout: BrainLayout
    header: str
    star: pygame.Rect | None
    """Where the elite's star was drawn, or None."""
    lines: int
    """Lines in the line layer: one per weight between two layers."""
    nodes: tuple[tuple[Point, tuple[int, int, int]], ...]
    """(center, color) of every node: inputs, then hidden, then outputs."""
    outputs: tuple[str, str]
    """The turn and throttle values shown."""


class BrainPainter:
    """Draws the brain view. Keeps the line layer of the last critter it drew, and the
    fonts and fixed labels of every size, so a frame redraws only what changes."""

    def __init__(self) -> None:
        if not pygame.font.get_init():
            pygame.font.init()
        self._fonts: dict[int, pygame.font.Font] = {}
        self._texts: dict[tuple[str, int, tuple[int, int, int]], pygame.Surface] = {}
        self._stars: dict[int, pygame.Surface] = {}
        self._view: pygame.Surface | None = None
        self._layer: pygame.Surface | None = None
        self._layer_key: tuple | None = None
        self._layer_lines = 0
        self.layer_builds = 0
        """How many times the line layer was drawn; the rest of the calls reused it."""

    def draw(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        activity: BrainActivity,
        weights: Weights,
        species: str,
        rank: int,
        elite: bool,
        opacity: int = 255,
    ) -> BrainDrawing:
        """Draw the view of one critter into `rect` of `surface`.

        `activity` is the critter's brain at this tick, `weights` its weights (a stack of
        one), `rank` its position in its species' rank order (0 first). `opacity` is that of
        the background: below 255, what is under the view shows through it.
        """
        rect = pygame.Rect(rect)
        hidden = weights.w1.shape[2]
        local = brain_layout(pygame.Rect((0, 0), rect.size), hidden)
        view = self._view_surface(rect.size)
        view.fill((*BACKGROUND, opacity))
        view.blit(self._line_layer(local, weights), (0, 0))

        nodes = []
        for centers, values in (
            (local.inputs, activity.inputs),
            (local.hidden, activity.hidden),
            (local.outputs, activity.outputs),
        ):
            for center, value in zip(centers, values, strict=True):
                color = node_color(value)
                pygame.draw.circle(view, color, center, local.radius)
                pygame.draw.circle(view, NODE_OUTLINE, center, local.radius, 1)
                nodes.append((center, color))

        self._draw_input_labels(view, local, float(activity.inputs[ENERGY]))
        outputs = output_texts(*activity.outputs)
        self._draw_output_labels(view, local, outputs)
        header = header_text(species, rank)
        star = self._draw_header(view, local, header, elite)

        surface.blit(view, rect.topleft)
        offset = rect.topleft
        return BrainDrawing(
            layout=brain_layout(rect, hidden),
            header=header,
            star=star.move(offset) if star else None,
            lines=self._layer_lines,
            nodes=tuple(((x + offset[0], y + offset[1]), c) for (x, y), c in nodes),
            outputs=outputs,
        )

    def _view_surface(self, size: tuple[int, int]) -> pygame.Surface:
        if self._view is None or self._view.get_size() != size:
            self._view = pygame.Surface(size, pygame.SRCALPHA)
        return self._view

    def _line_layer(self, layout: BrainLayout, weights: Weights) -> pygame.Surface:
        """The lines of one critter's weights, drawn again only for another critter or size.

        Weak lines are drawn first, so where lines cross, the stronger one is on top.
        """
        w1, w2 = np.asarray(weights.w1[0]), np.asarray(weights.w2[0])
        key = (layout.rect.size, w1.tobytes(), w2.tobytes())
        if key == self._layer_key:
            return self._layer
        layer = pygame.Surface(layout.rect.size, pygame.SRCALPHA)
        lines = [
            (abs(float(w1[i, j])), float(w1[i, j]), a, b)
            for i, a in enumerate(layout.inputs)
            for j, b in enumerate(layout.hidden)
        ] + [
            (abs(float(w2[j, k])), float(w2[j, k]), a, b)
            for j, a in enumerate(layout.hidden)
            for k, b in enumerate(layout.outputs)
        ]
        lines.sort(key=lambda line: line[0])
        for _, w, a, b in lines:
            color, width = edge_style(w, layout.edge_width)
            pygame.draw.line(layer, color, a, b, width)
        self._layer, self._layer_key, self._layer_lines = layer, key, len(lines)
        self.layer_builds += 1
        return layer

    def _font(self, size: int) -> pygame.font.Font:
        if size not in self._fonts:
            self._fonts[size] = pygame.font.Font(None, size)
        return self._fonts[size]

    def _text(self, text: str, size: int, color: tuple[int, int, int]) -> pygame.Surface:
        key = (text, size, color)
        if key not in self._texts:
            self._texts[key] = self._font(size).render(text, True, color)
        return self._texts[key]

    def _draw_input_labels(self, view: pygame.Surface, layout: BrainLayout, energy: float):
        """Each sensor group's label beside its color mark, and `ROW_LABELS` by the rows."""
        row = 0
        for label, kind, count in GROUPS:
            ys = [y for _, y in layout.inputs[row : row + count]]
            middle = (ys[0] + ys[-1]) // 2
            mark = layout.mark.copy()
            mark.centery = middle
            if kind:
                pygame.draw.rect(view, LINE_COLORS[kind], mark, border_radius=mark.height // 2)
            else:
                _draw_gauge(view, mark, energy)
            text = self._text(label, layout.group_font, TEXT_COLOR)
            view.blit(text, text.get_rect(midleft=(layout.group_label_x, middle)))
            if count > 1:
                for (_, y), name in zip(layout.inputs[row : row + count], ROW_LABELS, strict=True):
                    text = self._text(name, layout.row_font, MUTED_TEXT_COLOR)
                    view.blit(text, text.get_rect(midright=(layout.row_label_x, y)))
            row += count

    def _draw_output_labels(
        self, view: pygame.Surface, layout: BrainLayout, values: tuple[str, str]
    ) -> None:
        """Each output's name, and its value under it, to the right of the node."""
        for (_, y), name, value in zip(layout.outputs, ("turn", "throttle"), values, strict=True):
            name_text = self._text(name, layout.row_font, MUTED_TEXT_COLOR)
            value_text = self._text(value, layout.group_font, TEXT_COLOR)
            view.blit(name_text, name_text.get_rect(bottomleft=(layout.output_label_x, y)))
            view.blit(value_text, value_text.get_rect(topleft=(layout.output_label_x, y)))

    def _draw_header(
        self, view: pygame.Surface, layout: BrainLayout, text: str, elite: bool
    ) -> pygame.Rect | None:
        """The header text, then the star of an elite; returns the star's rectangle."""
        size = layout.header.height
        label = self._text(text, size, TEXT_COLOR)
        where = label.get_rect(midleft=layout.header.midleft)
        view.blit(label, where)
        if not elite:
            return None
        star_size = round(size * 0.8)
        if star_size not in self._stars:
            self._stars[star_size] = make_star(star_size)
        star = self._stars[star_size]
        star_rect = star.get_rect(midleft=(where.right + round(size * 0.3), where.centery))
        view.blit(star, star_rect)
        return star_rect
