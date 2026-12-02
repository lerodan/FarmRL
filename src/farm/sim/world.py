"""The simulated world: clock, random streams and apples.

State lives in fixed-capacity numpy arrays so that later slices can update every entity
in one vectorized operation per tick.
"""

import numpy as np

from farm.config import FarmConfig
from farm.sim.layout import FarmLayout

# One independent random stream per subsystem, all derived from the round seed.
# Append new names at the end only: a child stream depends on its position in this
# tuple, so appending keeps every existing stream unchanged for the same seed.
_STREAMS = ("apples",)


class World:
    """One round of the farm, fully determined by its configuration and seed."""

    def __init__(self, config: FarmConfig, seed: int) -> None:
        self.config = config
        self.seed = seed
        self.layout = FarmLayout.from_config(config.world)
        self.tick = 0

        children = np.random.SeedSequence(seed).spawn(len(_STREAMS))
        self._rng = {
            name: np.random.default_rng(child)
            for name, child in zip(_STREAMS, children, strict=True)
        }

        cap = config.apples.max_count
        self.apple_pos = np.zeros((cap, 2), dtype=np.float64)
        """Apple centers by slot, shape (cap, 2). Only slots marked active are on the field."""
        self.apple_active = np.zeros(cap, dtype=bool)
        """Which slots hold an apple on the field."""

        self._spawn_apples(config.apples.initial_count)

    @property
    def seconds(self) -> float:
        """Simulated time since the round started."""
        return self.tick / self.config.world.ticks_per_second

    @property
    def apple_count(self) -> int:
        return int(np.count_nonzero(self.apple_active))

    def apple_positions(self) -> np.ndarray:
        """Centers of the apples on the field, shape (apple_count, 2)."""
        return self.apple_pos[self.apple_active]

    def step(self) -> None:
        """Advance the world by one tick."""
        self.tick += 1
        if self.tick % self.config.apples.spawn_interval_ticks == 0:
            self._spawn_apples(1)

    def remove_apples(self, slots: np.ndarray) -> None:
        """Take apples off the field. `slots` indexes `apple_pos` (integer indices or a mask)."""
        self.apple_active[slots] = False

    def _spawn_apples(self, count: int) -> None:
        """Place up to `count` apples in free slots. At the cap, nothing happens."""
        free = np.flatnonzero(~self.apple_active)[:count]
        if free.size == 0:
            return
        rng = self._rng["apples"]
        r = self.config.apples.radius
        inside = self.layout.interior
        self.apple_pos[free, 0] = rng.uniform(inside.left + r, inside.right - r, size=free.size)
        self.apple_pos[free, 1] = rng.uniform(inside.top + r, inside.bottom - r, size=free.size)
        self.apple_active[free] = True
