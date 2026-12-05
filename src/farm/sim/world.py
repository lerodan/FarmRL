"""The simulated world: clock, random streams, apples, critters and foxes.

State lives in fixed-capacity numpy arrays so that every entity is updated in one
vectorized operation per tick.
"""

import math
from collections.abc import Mapping
from enum import IntEnum
from typing import NamedTuple

import numpy as np

from farm.config import FarmConfig
from farm.neuro.brain import Weights, forward, layers
from farm.sim.critters import Critters, DeathCause, eat
from farm.sim.foxes import Foxes
from farm.sim.layout import FarmLayout
from farm.sim.senses import Targets, find_targets, sense

# One independent random stream per subsystem, all derived from the round seed.
# Append new names at the end only: a child stream depends on its position in this
# tuple, so appending keeps every existing stream unchanged for the same seed.
_STREAMS = ("apples", "critters")


class EndReason(IntEnum):
    """Why a round ended."""

    FEW_LEFT = 1
    """Every species was down to `round.end_alive` critters alive or fewer."""
    TICK_CAP = 2
    """The round reached `round.max_ticks`."""

    @property
    def text(self) -> str:
        return "few critters left" if self is EndReason.FEW_LEFT else "tick cap"


class BrainActivity(NamedTuple):
    """One critter's brain at one tick: what it senses and what it computes from that."""

    inputs: np.ndarray
    """The 16 senses, in input order (`INPUT_NAMES`), shape (16,)."""
    hidden: np.ndarray
    """Hidden activations, shape (hidden,)."""
    outputs: np.ndarray
    """Turn and throttle outputs, each between -1 and 1, shape (2,)."""


class RoundOverError(RuntimeError):
    """A world was stepped after its round ended."""


class World:
    """One round of the farm, fully determined by its configuration, seed and genomes."""

    def __init__(
        self,
        config: FarmConfig,
        seed: int,
        genomes: Mapping[str, np.ndarray] | None = None,
    ) -> None:
        """`genomes` maps each species name to its genomes, shape (per_species, genome_size).

        Without genomes the world has no critters and no foxes: the farm with apples only.
        """
        self.config = config
        self.seed = seed
        self.layout = FarmLayout.from_config(config.world, config.foxes.entry)
        self.diagonal = math.hypot(config.world.width, config.world.height)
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

        self.critters: Critters | None = None
        self.foxes: Foxes | None = None
        if genomes is not None:
            self.critters = Critters(config, self.layout, genomes, self._rng["critters"])
            self.foxes = Foxes(config, self.layout)

        self.end_tick: int | None = None
        """The tick at which the round ended, or None while it goes on."""
        self.end_reason: EndReason | None = None
        self._check_end()

    @property
    def seconds(self) -> float:
        """Simulated time since the round started."""
        return self.tick / self.config.world.ticks_per_second

    @property
    def round_over(self) -> bool:
        """Whether the round has ended. The empty farm (no critters) never ends."""
        return self.end_reason is not None

    @property
    def apple_count(self) -> int:
        return int(np.count_nonzero(self.apple_active))

    def apple_positions(self) -> np.ndarray:
        """Centers of the apples on the field, shape (apple_count, 2)."""
        return self.apple_pos[self.apple_active]

    def sense(self) -> np.ndarray:
        """What every critter perceives right now, shape (critters, 16)."""
        c = self.critters
        return sense(
            c.pos,
            c.heading,
            c.alive,
            c.energy_fraction,
            self.apple_positions(),
            self.foxes.pos,
            self.layout.interior,
            self.diagonal,
        )

    def find_targets(self) -> Targets:
        """What every critter's sensors look at right now, before encoding."""
        c = self.critters
        return find_targets(
            c.pos, c.alive, self.apple_positions(), self.foxes.pos, self.layout.interior
        )

    def sensed_targets(self, row: int) -> dict[str, tuple[float, float] | None]:
        """The point each target sensor of the critter at `row` reads right now, by kind
        (`TARGET_KINDS`), or None for an absent target. The viewer draws these as lines.
        """
        return self.find_targets().points(self.critters.pos, row)

    def brain_activity(self, row: int) -> BrainActivity:
        """The brain of the critter at `row` right now: its senses, and the hidden and output
        activations computed from them. These outputs are the ones the next `step()` acts on.
        """
        c = self.critters
        weights = Weights(*(w[row : row + 1] for w in c.weights))
        inputs = self.sense()[row : row + 1]
        hidden, outputs = layers(weights, inputs)
        return BrainActivity(inputs[0], hidden[0], outputs[0])

    def step(self) -> None:
        """Advance the world by one tick.

        The order is fixed (spec `round-lifecycle`): sense, think, move and push the critters,
        move and push the foxes and resolve catches, then eating, energy drain and
        starvation, then new apples. Then the end of the round is checked.

        Raises `RoundOverError` once the round is over, without changing anything.
        """
        if self.round_over:
            raise RoundOverError(
                f"the round is over: it ended at tick {self.end_tick} "
                f"({self.end_reason.text}); create a new world to play another round"
            )
        tick = self.tick + 1
        c = self.critters
        if c is not None:
            outputs = forward(c.weights, self.sense())
            c.act(outputs)
            c.push_apart()
            caught = self.foxes.hunt(tick, c.pos, c.alive, c.radius)
            c.kill(caught, tick, DeathCause.CAUGHT)
            eaten = eat(
                c.pos,
                c.alive,
                c.energy,
                c.max_energy,
                c.energy_per_apple,
                c.apples_eaten,
                self.apple_pos,
                self.apple_active,
                reach=c.radius + self.config.apples.radius,
            )
            self.remove_apples(eaten)
            c.drain(tick)
        self.tick = tick
        if self.tick % self.config.apples.spawn_interval_ticks == 0:
            self._spawn_apples(1)
        self._check_end()

    def _check_end(self) -> None:
        """End the round if every species is down to the threshold, or at the tick cap.

        The species condition comes first: when both hold at once, few critters are left.
        """
        c = self.critters
        if c is None or self.round_over:
            return
        alive = np.bincount(c.species[c.alive], minlength=len(c.names))
        if np.all(alive <= self.config.round.end_alive):
            self.end_reason = EndReason.FEW_LEFT
        elif self.tick >= self.config.round.max_ticks:
            self.end_reason = EndReason.TICK_CAP
        else:
            return
        self.end_tick = self.tick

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
