"""Farm geometry, shared by the simulation and the renderer.

The world is a grid of square tiles. The outermost ring is fence, except for the openings
where foxes come in: by default the gate, three tiles in the middle of the bottom row
(slice S7a), or, for runs trained before it, the four corner tiles (slice S3). A courtyard
sits at the center of the world. Nothing else in the code computes geometry.
"""

from dataclasses import dataclass
from enum import IntEnum

import numpy as np

from farm.config import FOX_ENTRIES, WorldConfig

GATE_TILES = 3
"""Width of the gate, in tiles. The gate image is drawn for exactly this width."""


class Tile(IntEnum):
    GROUND = 0
    FENCE = 1
    OPENING = 2
    COURTYARD = 3


@dataclass(frozen=True)
class Rect:
    """An axis-aligned rectangle in world units, from (left, top) to (right, bottom)."""

    left: float
    top: float
    right: float
    bottom: float

    @property
    def width(self) -> float:
        return self.right - self.left

    @property
    def height(self) -> float:
        return self.bottom - self.top


@dataclass(frozen=True, eq=False)
class FarmLayout:
    """The farm's tile grid and the regions derived from it."""

    tile_size: int
    grid: np.ndarray
    """Tile kinds, shape (rows, cols), read-only. Index as grid[row, col]."""
    interior: Rect
    """The area inside the fence."""
    courtyard: Rect
    openings: tuple[tuple[float, float], ...]
    """Opening centers, where foxes arrive: the gate's center, or, with the corner openings,
    top-left, top-right, bottom-left, bottom-right."""
    gate: Rect | None
    """The gate's tiles, or None with the corner openings."""

    @classmethod
    def from_config(cls, world: WorldConfig, entry: str) -> "FarmLayout":
        """The layout of `world`, with the openings of fox entry `entry` (`foxes.entry`)."""
        if entry not in FOX_ENTRIES:
            raise ValueError(f"unknown fox entry {entry!r}, expected one of {FOX_ENTRIES}")
        size, rows, cols = world.tile_size, world.rows, world.cols

        grid = np.full((rows, cols), Tile.GROUND, dtype=np.int8)
        grid[0, :] = grid[-1, :] = Tile.FENCE
        grid[:, 0] = grid[:, -1] = Tile.FENCE
        if entry == "corners":
            cells = [(0, 0), (0, cols - 1), (rows - 1, 0), (rows - 1, cols - 1)]
            openings = tuple(((col + 0.5) * size, (row + 0.5) * size) for row, col in cells)
            gate = None
        else:
            first = (cols - GATE_TILES) // 2
            cells = [(rows - 1, first + k) for k in range(GATE_TILES)]
            gate = Rect(first * size, (rows - 1) * size, (first + GATE_TILES) * size, rows * size)
            openings = (((gate.left + gate.right) / 2, (gate.top + gate.bottom) / 2),)
        for row, col in cells:
            grid[row, col] = Tile.OPENING

        first_col = (cols - world.courtyard_cols) // 2
        first_row = (rows - world.courtyard_rows) // 2
        grid[
            first_row : first_row + world.courtyard_rows,
            first_col : first_col + world.courtyard_cols,
        ] = Tile.COURTYARD
        grid.setflags(write=False)

        interior = Rect(size, size, world.width - size, world.height - size)
        courtyard = Rect(
            first_col * size,
            first_row * size,
            (first_col + world.courtyard_cols) * size,
            (first_row + world.courtyard_rows) * size,
        )
        return cls(size, grid, interior, courtyard, openings, gate)
