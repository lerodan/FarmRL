import numpy as np
import pytest

from farm.config import ConfigError, WorldConfig
from farm.sim.layout import FarmLayout, Rect, Tile


@pytest.fixture
def layout() -> FarmLayout:
    return FarmLayout.from_config(WorldConfig())


def test_default_grid(layout):
    assert layout.grid.shape == (24, 43)
    assert layout.tile_size == 50
    assert layout.grid.shape[1] * layout.tile_size == 2150
    assert layout.grid.shape[0] * layout.tile_size == 1200


def test_ring_tiles_are_fence_except_corners(layout):
    grid = layout.grid
    ring = np.zeros(grid.shape, dtype=bool)
    ring[0, :] = ring[-1, :] = ring[:, 0] = ring[:, -1] = True
    corners = np.zeros(grid.shape, dtype=bool)
    corners[[0, 0, -1, -1], [0, -1, 0, -1]] = True

    assert np.all(grid[ring & ~corners] == Tile.FENCE)
    assert not np.any(grid[~ring] == Tile.FENCE)


def test_area_inside_the_fence(layout):
    assert layout.interior == Rect(50, 50, 2100, 1150)


def test_four_corner_openings(layout):
    for row, col in [(0, 0), (0, 42), (23, 0), (23, 42)]:
        assert layout.grid[row, col] == Tile.OPENING
    assert np.count_nonzero(layout.grid == Tile.OPENING) == 4
    assert layout.openings == ((25, 25), (2125, 25), (25, 1175), (2125, 1175))


def test_courtyard_position(layout):
    assert layout.courtyard == Rect(800, 400, 1350, 800)
    assert np.all(layout.grid[8:16, 16:27] == Tile.COURTYARD)
    assert np.count_nonzero(layout.grid == Tile.COURTYARD) == 11 * 8


def test_courtyard_that_does_not_fit():
    with pytest.raises(ConfigError, match="courtyard"):
        WorldConfig(courtyard_cols=42)


def test_grid_is_read_only(layout):
    with pytest.raises(ValueError):
        layout.grid[5, 5] = Tile.FENCE
