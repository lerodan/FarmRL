"""One round, start to end, and the result it reports for each critter.

The round is what the genetic algorithm scores: a critter's fitness is how many ticks it
stayed alive. `play_round` runs a whole round without a display and returns the results.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import IntEnum

import numpy as np

from farm.config import FarmConfig
from farm.sim.world import EndReason, World


class Outcome(IntEnum):
    """How a critter's round ended. Values match `DeathCause`, with NONE as SURVIVED."""

    SURVIVED = 0
    STARVED = 1
    CAUGHT = 2


@dataclass(frozen=True, eq=False)
class RoundResult:
    """The result of a finished round. Arrays have one entry per critter, in genome order:
    the species blocks in configuration order, each in the order its genomes were given."""

    end_tick: int
    end_reason: EndReason
    names: tuple[str, ...]
    """Species names; `species` holds indices into this tuple."""
    species: np.ndarray
    ticks_alive: np.ndarray
    """The tick of death, or the end tick for a critter that survived."""
    apples_eaten: np.ndarray
    outcome: np.ndarray
    """`Outcome` values."""

    def __len__(self) -> int:
        return len(self.species)

    def of_species(self, name: str) -> slice:
        """The entries of one species, a contiguous block in genome order."""
        index = self.names.index(name)
        rows = np.flatnonzero(self.species == index)
        return slice(int(rows[0]), int(rows[-1]) + 1) if rows.size else slice(0, 0)


def round_result(world: World) -> RoundResult:
    """The results of a world whose round is over. The arrays are copies."""
    c = world.critters
    if c is None or not world.round_over:
        raise ValueError("round_result needs a world with critters whose round is over")
    return RoundResult(
        end_tick=world.end_tick,
        end_reason=world.end_reason,
        names=c.names,
        species=c.species.copy(),
        ticks_alive=np.where(c.alive, world.end_tick, c.death_tick).astype(np.int32),
        apples_eaten=c.apples_eaten.copy(),
        outcome=c.death_cause.copy(),
    )


def play_round(config: FarmConfig, seed: int, genomes: Mapping[str, np.ndarray]) -> RoundResult:
    """Play one whole round headless, from tick 0 to its end, and return the results."""
    world = World(config, seed, genomes)
    while not world.round_over:
        world.step()
    return round_result(world)
