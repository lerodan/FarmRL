"""The static farm: drawn once per run, then copied under every frame.

Layers, bottom to top: grass everywhere, decoration on plain ground, the courtyard, the
fence. All random choices come from the decoration seed, never from the round seed, so
every round and every video shows the same farm.
"""

import numpy as np
import pygame

from farm.config import RenderConfig
from farm.render.assets import Assets
from farm.sim.layout import FarmLayout, Tile

PAPER = (255, 255, 255)
"""Color under the tiles. The sketch tiles fade to transparent at their edges, so this
shows through as light grid lines, as in the original art."""

OPAQUE_MASKS = (0xFF0000, 0x00FF00, 0x0000FF, 0)
"""32-bit RGB with no alpha channel."""


def opaque_surface(size: tuple[int, int]) -> pygame.Surface:
    """A surface with no alpha channel, whatever the display's pixel format.

    On macOS the window surface has an alpha channel, and a plain `Surface().convert()`
    inherits it. Blitting a sprite with per-pixel alpha onto such a surface overwrites the
    destination's alpha with the sprite's, so most of the frame turned transparent: the
    window showed black and every moving sprite left a trail. With no alpha channel, sprites
    blend normally, and copying the frame to the window fills alpha with fully opaque.
    """
    return pygame.Surface(size, 0, 32, OPAQUE_MASKS)


def render_background(layout: FarmLayout, assets: Assets, render: RenderConfig) -> pygame.Surface:
    rows, cols = layout.grid.shape
    size = layout.tile_size
    surface = opaque_surface((cols * size, rows * size))
    surface.fill(PAPER)

    # Draw every random choice up front, for every tile, so the result depends only on
    # the decoration seed and the grid size.
    rng = np.random.default_rng(render.decoration_seed)
    grass_turns = rng.integers(0, 4, size=(rows, cols))
    decorated = rng.random(size=(rows, cols)) < render.decoration_density
    use_overlay = rng.integers(0, 2, size=(rows, cols)).astype(bool)
    decoration_turns = rng.integers(0, 4, size=(rows, cols))

    grass = _rotations(assets.grass)
    floor_plants = _rotations(assets.floor_plants)
    plants = _rotations(assets.plants)

    for row in range(rows):
        for col in range(cols):
            pos = (col * size, row * size)
            surface.blit(grass[grass_turns[row, col]], pos)
            if layout.grid[row, col] == Tile.GROUND and decorated[row, col]:
                turn = decoration_turns[row, col]
                surface.blit((plants if use_overlay[row, col] else floor_plants)[turn], pos)

    for row, col in np.argwhere(layout.grid == Tile.COURTYARD):
        surface.blit(assets.courtyard, (col * size, row * size))

    _draw_fence(surface, layout, assets.fence)
    return surface


def _draw_fence(surface: pygame.Surface, layout: FarmLayout, fence: pygame.Surface) -> None:
    """Draw the fence with its wall band facing the inside, along the edge of the interior.

    Critters are clamped to the interior, so the visible wall is where they stop. Each
    segment's band has a closed outline at both ends, so the fence ends cleanly beside
    the corner openings.
    """
    rows, cols = layout.grid.shape
    size = layout.tile_size
    # pygame rotates counterclockwise. The source band runs along the top edge.
    facing = {
        "top": pygame.transform.rotate(fence, 180),
        "bottom": fence,
        "left": pygame.transform.rotate(fence, -90),
        "right": pygame.transform.rotate(fence, 90),
    }
    for row, col in np.argwhere(layout.grid == Tile.FENCE):
        if row == 0:
            side = "top"
        elif row == rows - 1:
            side = "bottom"
        elif col == 0:
            side = "left"
        else:
            side = "right"
        surface.blit(facing[side], (col * size, row * size))


def _rotations(tile: pygame.Surface) -> list[pygame.Surface]:
    return [pygame.transform.rotate(tile, 90 * turn) for turn in range(4)]
