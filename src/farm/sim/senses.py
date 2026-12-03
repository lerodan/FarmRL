"""What a critter perceives: the 16 inputs of its brain.

Coordinates follow the screen: x grows to the right and y grows downward. A heading of 0
points toward +x, and a growing heading turns clockwise on screen. Angles to targets are
measured from the critter's heading in the same sense, so a positive angle (sin > 0) means
the target is to the critter's right, and a positive turn output turns toward it.

Each target is three inputs: sin(angle), cos(angle), and proximity 1 - distance / D, where
D is the world diagonal. A target that does not exist reads (0, 0, 0).

`find_targets` finds what each sensor looks at; `sense` encodes it. The viewer draws the
same targets, so its sensor lines show exactly what the brain senses.
"""

from dataclasses import dataclass

import numpy as np

from farm.sim.layout import Rect

SENSOR_COUNT = 16
INPUT_NAMES = (
    "apple sin", "apple cos", "apple proximity",
    "fox 1 sin", "fox 1 cos", "fox 1 proximity",
    "fox 2 sin", "fox 2 cos", "fox 2 proximity",
    "fence sin", "fence cos", "fence proximity",
    "critter sin", "critter cos", "critter proximity",
    "energy",
)  # fmt: skip
"""Input names in order, for the brain view and the slides."""

APPLE, FOX_1, FOX_2, FENCE, NEIGHBOR = (slice(k, k + 3) for k in range(0, 15, 3))
ENERGY = 15

TARGET_KINDS = ("apple", "fox_1", "fox_2", "fence", "neighbor")
"""The five targets the sensors look for, in input order."""


@dataclass(frozen=True, eq=False)
class Targets:
    """What each critter's sensors found, before encoding.

    Each field is a pair: the offset from the critter's center to the target, shape (n, 2),
    and its distance, shape (n,). A target that does not exist has an infinite distance.
    """

    apple: tuple[np.ndarray, np.ndarray]
    fox_1: tuple[np.ndarray, np.ndarray]
    fox_2: tuple[np.ndarray, np.ndarray]
    fence: tuple[np.ndarray, np.ndarray]
    neighbor: tuple[np.ndarray, np.ndarray]

    def points(self, pos: np.ndarray, row: int) -> dict[str, tuple[float, float] | None]:
        """The target points of the critter at `row`, which is at `pos[row]`; None if absent."""
        x, y = pos[row]
        found = {}
        for kind in TARGET_KINDS:
            offset, dist = getattr(self, kind)
            present = np.isfinite(dist[row])
            found[kind] = (
                (float(x + offset[row, 0]), float(y + offset[row, 1])) if present else None
            )
        return found


def find_targets(
    pos: np.ndarray, alive: np.ndarray, apples: np.ndarray, foxes: np.ndarray, interior: Rect
) -> Targets:
    """The targets every critter senses: nearest apple, two nearest foxes, nearest fence point
    and nearest other living critter. Arguments are as in `sense`.
    """
    apple = _nearest(pos, apples, k=1)[0]
    fox_1, fox_2 = _nearest(pos, foxes, k=2)

    # Other living critters: never yourself, never the dead.
    offset = pos[None, :, :] - pos[:, None, :]
    dist = np.hypot(offset[..., 0], offset[..., 1])
    dist[:, ~alive] = np.inf
    np.fill_diagonal(dist, np.inf)
    neighbor = _pick(offset, dist, dist.argmin(axis=1))

    return Targets(apple, fox_1, fox_2, _fence(pos, interior), neighbor)


def sense(
    pos: np.ndarray,
    heading: np.ndarray,
    alive: np.ndarray,
    energy_fraction: np.ndarray,
    apples: np.ndarray,
    foxes: np.ndarray,
    interior: Rect,
    diagonal: float,
) -> np.ndarray:
    """Inputs of every critter, shape (n, 16), float32. Rows of dead critters are zero.

    `pos` (n, 2), `heading` (n,), `alive` (n,) and `energy_fraction` (n,) describe the
    critters. `apples` (a, 2) and `foxes` (k, 2) are the positions of the apples on the field
    and of the foxes; either may be empty.
    """
    n = len(pos)
    out = np.zeros((n, SENSOR_COUNT), dtype=np.float32)
    if n == 0:
        return out
    targets = find_targets(pos, alive, apples, foxes, interior)
    out[:, :ENERGY] = encode_targets(targets, heading, diagonal)
    out[:, ENERGY] = energy_fraction
    out[~alive] = 0
    return out


def encode_targets(targets: Targets, heading: np.ndarray, diagonal: float) -> np.ndarray:
    """Inputs 1–15 of every critter from its targets, shape (n, 15), float64."""
    frame = (np.cos(heading), np.sin(heading), diagonal)
    return np.concatenate(
        [_encode(*getattr(targets, kind), *frame) for kind in TARGET_KINDS], axis=1
    )


def _nearest(pos: np.ndarray, targets: np.ndarray, k: int) -> list[tuple]:
    """The k nearest targets of each critter, nearest first, as (offset, distance) pairs.

    A missing target has an infinite distance.
    """
    n = len(pos)
    missing = (np.zeros((n, 2)), np.full(n, np.inf))
    if len(targets) == 0:
        return [missing] * k
    offset = targets[None, :, :] - pos[:, None, :]
    dist = np.hypot(offset[..., 0], offset[..., 1])
    if k == 1:
        return [_pick(offset, dist, dist.argmin(axis=1))]
    order = np.argsort(dist, axis=1, kind="stable")
    return [
        _pick(offset, dist, order[:, rank]) if rank < len(targets) else missing for rank in range(k)
    ]


def _pick(offset: np.ndarray, dist: np.ndarray, column: np.ndarray) -> tuple:
    rows = np.arange(len(column))
    return offset[rows, column], dist[rows, column]


def _fence(pos: np.ndarray, interior: Rect) -> tuple:
    """Offset to the nearest point on the edge of the area inside the fence, and its distance."""
    x, y = pos[:, 0], pos[:, 1]
    gaps = np.stack([x - interior.left, interior.right - x, y - interior.top, interior.bottom - y])
    side = gaps.argmin(axis=0)
    dist = gaps.min(axis=0)
    offset = np.zeros_like(pos)
    rows = np.arange(len(pos))
    axis = np.where(side < 2, 0, 1)  # left/right move along x, top/bottom along y
    sign = np.where(side % 2 == 0, -1.0, 1.0)  # left/top are behind the smaller coordinate
    offset[rows, axis] = sign * dist
    return offset, dist


def _encode(
    offset: np.ndarray, dist: np.ndarray, cos_h: np.ndarray, sin_h: np.ndarray, diagonal: float
) -> np.ndarray:
    """sin(angle), cos(angle) and proximity of one target per critter, shape (n, 3)."""
    present = np.isfinite(dist)
    safe = np.where(present & (dist > 0), dist, 1.0)
    dx, dy = offset[:, 0], offset[:, 1]
    ahead = dx * cos_h + dy * sin_h  # component along the heading
    right = -dx * sin_h + dy * cos_h  # component toward the critter's right
    encoded = np.stack([right / safe, ahead / safe, 1.0 - np.where(present, dist, 0) / diagonal])
    return np.where(present, encoded, 0.0).T
