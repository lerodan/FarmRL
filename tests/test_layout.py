import numpy as np
import pytest

from farm.config import ConfigError, WorldConfig
from farm.sim.layout import FarmLayout, Rect, Tile


@pytest.fixture
def layout() -> FarmLayout:
    return FarmLayout.from_config(WorldConfig(), "gate")


@pytest.fixture
def corners() -> FarmLayout:
    return FarmLayout.from_config(WorldConfig(), "corners")


def ring_mask(shape) -> np.ndarray:
    ring = np.zeros(shape, dtype=bool)
    ring[0, :] = ring[-1, :] = ring[:, 0] = ring[:, -1] = True
    return ring


def test_default_grid(layout):
    assert layout.grid.shape == (24, 43)
    assert layout.tile_size == 50
    assert layout.grid.shape[1] * layout.tile_size == 2150
    assert layout.grid.shape[0] * layout.tile_size == 1200


def test_ring_tiles_are_fence_except_the_gate(layout):
    grid = layout.grid
    ring = ring_mask(grid.shape)
    gate = np.zeros(grid.shape, dtype=bool)
    gate[23, 20:23] = True

    assert np.all(grid[ring & ~gate] == Tile.FENCE)
    assert np.all(grid[gate] == Tile.OPENING)
    assert not np.any(grid[~ring] == Tile.FENCE)


def test_ring_tiles_with_the_corner_openings(corners):
    grid = corners.grid
    ring = ring_mask(grid.shape)
    corner = np.zeros(grid.shape, dtype=bool)
    corner[[0, 0, -1, -1], [0, -1, 0, -1]] = True

    assert np.all(grid[ring & ~corner] == Tile.FENCE)
    assert not np.any(grid[~ring] == Tile.FENCE)


def test_area_inside_the_fence(layout, corners):
    assert layout.interior == Rect(50, 50, 2100, 1150)
    assert corners.interior == Rect(50, 50, 2100, 1150)


def test_the_gate(layout):
    assert np.count_nonzero(layout.grid == Tile.OPENING) == 3
    assert layout.gate == Rect(1000, 1150, 1150, 1200)
    assert layout.openings == ((1075, 1175),)


def test_four_corner_openings(corners):
    for row, col in [(0, 0), (0, 42), (23, 0), (23, 42)]:
        assert corners.grid[row, col] == Tile.OPENING
    assert np.count_nonzero(corners.grid == Tile.OPENING) == 4
    assert corners.openings == ((25, 25), (2125, 25), (25, 1175), (2125, 1175))
    assert corners.gate is None


def test_unknown_entry():
    with pytest.raises(ValueError, match="roof"):
        FarmLayout.from_config(WorldConfig(), "roof")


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
