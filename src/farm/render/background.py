"""The static farm: drawn once per window, snapshot or video, then copied under every frame.

Layers, bottom to top: the lawn, the dirt courtyard, the wooden fence, the gate's posts, and a
vignette that darkens the field toward its edges. The gate's leaves move, so the frame draws
them (`farm.render.gate`). Every random choice comes from the decoration seed, with one
generator per layer, never from the round seed, so every round and every video shows the same
farm.
"""

from dataclasses import dataclass

import numpy as np
import pygame

from farm.config import RenderConfig
from farm.render.assets import FENCE_BOX, FENCE_HALF_POST, FENCE_POSTS, Assets
from farm.render.gate import split_gate
from farm.render.ground import dirt, lawn
from farm.sim.layout import GATE_TILES, FarmLayout

OPAQUE_MASKS = (0xFF0000, 0x00FF00, 0x0000FF, 0)
"""32-bit RGB with no alpha channel."""

LAWN_LAYER, DIRT_LAYER = 0, 1
"""Each layer's generator is seeded with (`render.decoration_seed`, layer)."""

GATE_OVERLAP = 8
"""How far the bottom fence runs under each of the gate's posts."""
CORNER_GAP_SIDE = 6
"""With the corner openings, how far the side fences reach into the corner tiles."""

VIGNETTE = 0.15
"""How much the vignette darkens the corners of the field."""
VIGNETTE_START = 0.55
"""Where the vignette starts, as a distance from the center in units of the half width and
half height (1 at the middle of each edge)."""
VIGNETTE_SPREAD = 0.85
VIGNETTE_POWER = 1.6


def opaque_surface(size: tuple[int, int]) -> pygame.Surface:
    """A surface with no alpha channel, whatever the display's pixel format.

    On macOS the window surface has an alpha channel, and a plain `Surface().convert()`
    inherits it. Blitting a sprite with per-pixel alpha onto such a surface overwrites the
    destination's alpha with the sprite's, so most of the frame turned transparent: the
    window showed black and every moving sprite left a trail. With no alpha channel, sprites
    blend normally, and copying the frame to the window fills alpha with fully opaque.
    """
    return pygame.Surface(size, 0, 32, OPAQUE_MASKS)


@dataclass(frozen=True)
class FenceRun:
    """Fence segments laid along one stretch of the border, with neighbors sharing a post."""

    side: str
    """`top`, `bottom`, `left` or `right`: the border the run is on."""
    start: float
    end: float
    """Where the run starts and ends, along x for `top` and `bottom`, along y for the sides."""
    segments: tuple[pygame.Rect, ...]
    """Where each segment is drawn, in order along the run."""


@dataclass(frozen=True)
class FencePlan:
    runs: tuple[FenceRun, ...]
    """In drawing order: the sides first, so the top and bottom runs' posts cap the corners."""
    gate: pygame.Rect


def gate_rect(layout: FarmLayout, fence_height: int, gate_size: tuple[int, int]) -> pygame.Rect:
    """Where the gate is drawn: centered on the middle tiles of the bottom row, its bottom
    level with the bottom fence's. It is drawn whatever the fox entry."""
    rows, cols = layout.grid.shape
    size = layout.tile_size
    first = (cols - GATE_TILES) // 2
    rect = pygame.Rect((0, 0), gate_size)
    rect.midbottom = (
        round((first + GATE_TILES / 2) * size),
        (rows - 1) * size + (size - fence_height) // 2 + fence_height,
    )
    return rect


def fence_plan(
    layout: FarmLayout, entry: str, fence_size: tuple[int, int], gate_size: tuple[int, int]
) -> FencePlan:
    """Where every fence segment and the gate go, for fox entry `entry` (`foxes.entry`).

    `fence_size` is a horizontal segment's size, `gate_size` the gate's. With the gate, the
    fence closes the corners, with a post centered on each corner tile; with the corner
    openings, it stops short of them.
    """
    rows, cols = layout.grid.shape
    size = layout.tile_size
    length, thickness = fence_size
    scale = thickness / FENCE_BOX[3]
    half_post = FENCE_HALF_POST * scale
    period = (FENCE_POSTS[1] - FENCE_POSTS[0]) * scale
    gate = gate_rect(layout, thickness, gate_size)

    near = (size - thickness) // 2  # the fence is centered in its ring of tiles
    top, bottom = near, (rows - 1) * size + near
    left, right = near, (cols - 1) * size + near
    if entry == "corners":  # stop short of the corner tiles
        x0, x1 = size, (cols - 1) * size
        y0, y1 = size - CORNER_GAP_SIDE, (rows - 1) * size + CORNER_GAP_SIDE
    else:  # end on a post centered on each corner tile
        x0, x1 = size / 2 - half_post, (cols - 0.5) * size + half_post
        y0, y1 = size / 2 - half_post, (rows - 0.5) * size + half_post

    def run(side: str, start: float, end: float) -> FenceRun:
        along = _spread(start, end, length, half_post, period)
        if side in ("top", "bottom"):
            y = top if side == "top" else bottom
            rects = (pygame.Rect(round(a), y, length, thickness) for a in along)
        else:
            x = left if side == "left" else right
            rects = (pygame.Rect(x, round(a), thickness, length) for a in along)
        return FenceRun(side, start, end, tuple(rects))

    return FencePlan(
        runs=(
            run("left", y0, y1),
            run("right", y0, y1),
            run("top", x0, x1),
            run("bottom", x0, gate.left + GATE_OVERLAP),
            run("bottom", gate.right - GATE_OVERLAP, x1),
        ),
        gate=gate,
    )


def _spread(start: float, end: float, length: int, half_post: float, period: float) -> list[float]:
    """Where segments of `length` start so that they run from `start` to `end`, as many as fit
    with one post shared between neighbors, spread evenly."""
    n = max(1, round((end - start - 2 * half_post) / period))
    if n == 1:
        return [(start + end - length) / 2]
    step = (end - start - length) / (n - 1)
    return [start + k * step for k in range(n)]


def render_background(
    layout: FarmLayout, assets: Assets, render: RenderConfig, entry: str
) -> pygame.Surface:
    """The farm under every frame, for fox entry `entry` (`foxes.entry`)."""
    rows, cols = layout.grid.shape
    size = (cols * layout.tile_size, rows * layout.tile_size)
    surface = opaque_surface(size)

    def generator(layer: int) -> np.random.Generator:
        return np.random.default_rng([render.decoration_seed, layer])

    surface.blit(lawn(size, generator(LAWN_LAYER), assets.tufts), (0, 0))
    c = layout.courtyard
    courtyard = pygame.Rect(round(c.left), round(c.top), round(c.width), round(c.height))
    surface.blit(dirt(courtyard.size, generator(DIRT_LAYER)), courtyard)

    plan = fence_plan(layout, entry, assets.fence.get_size(), assets.gate.get_size())
    turned = {
        "top": assets.fence,
        "bottom": assets.fence,
        "left": pygame.transform.rotate(assets.fence, 90),
        "right": pygame.transform.rotate(assets.fence, -90),
    }
    for fence_run in plan.runs:
        for rect in fence_run.segments:
            surface.blit(turned[fence_run.side], rect)
    surface.blit(split_gate(assets.gate).posts, plan.gate)

    w, h = size
    factors = vignette((np.arange(w) + 0.5)[:, None], (np.arange(h) + 0.5)[None, :], size)
    pixels = pygame.surfarray.pixels3d(surface)
    pixels[:] = (pixels * factors[:, :, None]).round().astype(np.uint8)
    del pixels  # unlock the surface
    return surface


def vignette(x, y, size: tuple[int, int]):
    """The factor the vignette multiplies the point (x, y) of a field of `size` by: 1 at the
    center, falling to 1 - `VIGNETTE` at the corners. Takes numbers or numpy arrays."""
    w, h = size
    distance = np.hypot((x - w / 2) / (w / 2), (y - h / 2) / (h / 2))
    fade = np.clip((distance - VIGNETTE_START) / VIGNETTE_SPREAD, 0, 1) ** VIGNETTE_POWER
    return 1 - VIGNETTE * fade
