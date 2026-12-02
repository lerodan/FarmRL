"""Critters: their state, where they spawn, and the rules they follow each tick.

State is one row per critter in parallel numpy arrays. Row k is genome k for the whole
round, in species blocks (all birds, then all rabbits, then all mice by default). Dead
critters keep their row and are masked out with `alive`.

Each rule is a function over whole arrays, with no per-critter Python loop.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import IntEnum

import numpy as np

from farm.config import FarmConfig, spawn_grid
from farm.neuro.brain import GENE_DTYPE, Architecture, Weights, random_genomes, unflatten
from farm.sim.layout import FarmLayout, Rect
from farm.sim.senses import SENSOR_COUNT

OUTPUT_COUNT = 2
"""Brain outputs: turn, then throttle."""

RANDOM_BRAINS_SALT = 0x6272_6169
"""Mixed with the round seed to draw `--random` brains from a stream of their own."""


class DeathCause(IntEnum):
    NONE = 0
    STARVED = 1
    CAUGHT = 2


@dataclass(frozen=True)
class CritterRecord:
    """What the world knows about one critter, for reports and tests."""

    species: str
    alive: bool
    energy_s: float
    apples_eaten: int
    death_tick: int | None
    death_cause: DeathCause | None


def architecture(config: FarmConfig) -> Architecture:
    """The critter brain: 16 senses in, the configured hidden layer, turn and throttle out."""
    return Architecture(SENSOR_COUNT, config.brain.hidden, OUTPUT_COUNT)


def random_population(config: FarmConfig, seed: int) -> dict[str, np.ndarray]:
    """Generation-0 genomes for every species, drawn from `seed`.

    The generator's entropy mixes the seed with a fixed salt, so it is independent of every
    stream the world splits from the same seed: the brains do not shift the round.
    """
    rng = np.random.default_rng([seed, RANDOM_BRAINS_SALT])
    arch = architecture(config)
    per_species, std = config.critters.per_species, config.brain.init_std
    return {name: random_genomes(arch, per_species, rng, std) for name in config.critters.names}


class Critters:
    """Every critter of one world, as parallel arrays."""

    def __init__(
        self,
        config: FarmConfig,
        layout: FarmLayout,
        genomes: Mapping[str, np.ndarray],
        rng: np.random.Generator,
    ) -> None:
        crit = config.critters
        arch = architecture(config)
        _check_genomes(config, arch, genomes)
        count = crit.count
        tps = config.world.ticks_per_second

        self.names = crit.names
        self.radius = crit.radius
        self.max_turn = crit.max_turn
        self.genomes = np.concatenate([genomes[name] for name in crit.names]).astype(GENE_DTYPE)
        """All genomes in row order, shape (n, genome_size)."""
        self.weights: Weights = unflatten(arch, self.genomes)

        self.species = np.repeat(np.arange(len(crit.species), dtype=np.int8), crit.per_species)
        """Index into the species tuple of the configuration."""
        species = crit.species
        self.speed = np.array([s.speed for s in species])[self.species]
        self.energy_per_apple = np.array([s.energy_per_apple_s * tps for s in species])[
            self.species
        ]
        """Energy one apple gives, in ticks."""
        self.max_energy = np.array([s.max_energy_s * tps for s in species])[self.species]
        """Full reserve, in ticks."""
        self.ticks_per_second = tps

        self.pos, self.heading = spawn(layout.courtyard, crit.radius, count, rng)
        self.energy = self.max_energy.copy()
        """Energy left, in ticks of life."""
        self.alive = np.ones(count, dtype=bool)
        self.apples_eaten = np.zeros(count, dtype=np.int32)
        self.death_tick = np.full(count, -1, dtype=np.int32)
        """Tick of death, or -1 while alive."""
        self.death_cause = np.full(count, DeathCause.NONE, dtype=np.int8)

        # Where a critter's center may be: one body radius inside the fence.
        inside = layout.interior
        r = crit.radius
        self.low = np.array([inside.left + r, inside.top + r])
        self.high = np.array([inside.right - r, inside.bottom - r])

    @property
    def count(self) -> int:
        return len(self.alive)

    @property
    def energy_fraction(self) -> np.ndarray:
        """Energy as a fraction of each critter's species maximum, between 0 and 1."""
        return self.energy / self.max_energy

    def alive_by_species(self) -> list[tuple[str, int]]:
        counts = np.bincount(self.species[self.alive], minlength=len(self.names))
        return [(name, int(n)) for name, n in zip(self.names, counts, strict=True)]

    def deaths_by_cause(self) -> list[tuple[str, int]]:
        """How many critters starved and how many were caught so far."""
        counts = np.bincount(self.death_cause, minlength=len(DeathCause))
        return [
            ("starved", int(counts[DeathCause.STARVED])),
            ("caught", int(counts[DeathCause.CAUGHT])),
        ]

    def record(self, k: int) -> CritterRecord:
        dead = not self.alive[k]
        return CritterRecord(
            species=self.names[self.species[k]],
            alive=not dead,
            energy_s=float(self.energy[k]) / self.ticks_per_second,
            apples_eaten=int(self.apples_eaten[k]),
            death_tick=int(self.death_tick[k]) if dead else None,
            death_cause=DeathCause(self.death_cause[k]) if dead else None,
        )

    def act(self, outputs: np.ndarray) -> None:
        """Turn, then move forward, every living critter; stop at the fence."""
        turn_and_move(
            self.pos,
            self.heading,
            self.alive,
            outputs.astype(np.float64),
            self.speed,
            self.max_turn,
            self.low,
            self.high,
        )

    def push_apart(self) -> None:
        push_apart(self.pos, self.alive, self.radius, self.low, self.high)

    def kill(self, rows: np.ndarray, tick: int, cause: DeathCause) -> None:
        """Record the death of the critters at `rows` (indices or a mask) at `tick`."""
        self.alive[rows] = False
        self.death_tick[rows] = tick
        self.death_cause[rows] = cause

    def drain(self, tick: int) -> np.ndarray:
        """Spend one tick of energy; critters left with none starve at `tick`. Returns them."""
        self.energy[self.alive] -= 1.0
        starved = np.flatnonzero(self.alive & (self.energy <= 0))
        self.energy[starved] = 0.0
        self.kill(starved, tick, DeathCause.STARVED)
        return starved


def spawn(
    courtyard: Rect, radius: float, count: int, rng: np.random.Generator
) -> tuple[np.ndarray, np.ndarray]:
    """Positions (count, 2) and headings (count,) for a new round.

    The courtyard is split into a grid of near-square cells (see `spawn_grid`). Each critter
    gets its own cell, chosen at random, and a uniform position inside it with its whole
    body in the cell, so no two bodies overlap. Headings are uniform in [-pi, pi).
    """
    cols, rows = spawn_grid(courtyard.width, courtyard.height, count)
    cell_w, cell_h = courtyard.width / cols, courtyard.height / rows
    cells = rng.permutation(cols * rows)[:count]
    col, row = cells % cols, cells // cols
    x = courtyard.left + col * cell_w + radius + rng.random(count) * (cell_w - 2 * radius)
    y = courtyard.top + row * cell_h + radius + rng.random(count) * (cell_h - 2 * radius)
    heading = rng.uniform(-np.pi, np.pi, size=count)
    return np.stack([x, y], axis=1), heading


def turn_and_move(
    pos: np.ndarray,
    heading: np.ndarray,
    alive: np.ndarray,
    outputs: np.ndarray,
    speed: np.ndarray,
    max_turn: float,
    low: np.ndarray,
    high: np.ndarray,
) -> None:
    """Apply brain outputs in place: turn by turn * max_turn, then move throttle * speed.

    Throttle is (output + 1) / 2, between 0 and 1. Positions are clipped to [low, high], so a
    critter that runs into the fence stops there and keeps its heading.
    """
    turn = outputs[alive, 0]
    throttle = (outputs[alive, 1] + 1.0) / 2.0
    h = heading[alive] + turn * max_turn
    h = (h + np.pi) % (2 * np.pi) - np.pi
    heading[alive] = h
    step = (throttle * speed[alive])[:, None] * np.stack([np.cos(h), np.sin(h)], axis=1)
    pos[alive] = np.clip(pos[alive] + step, low, high)


def push_apart(
    pos: np.ndarray, alive: np.ndarray, radius: float, low: np.ndarray, high: np.ndarray
) -> None:
    """Soft collision, in place: overlapping living critters push each other apart.

    Each critter moves by half of each overlap, along the line from the other critter's
    center to its own, summed over its neighbors. One pass per tick; whatever overlap is
    left is resolved on the next ticks. Critters at the same point separate along x, the
    lower row toward -x.
    """
    rows = np.flatnonzero(alive)
    if rows.size < 2:
        return
    p = pos[rows]
    offset = p[:, None, :] - p[None, :, :]  # from neighbor j to critter i
    dist = np.hypot(offset[..., 0], offset[..., 1])
    np.fill_diagonal(dist, np.inf)
    overlap = np.maximum(2 * radius - dist, 0.0)
    if not overlap.any():
        return
    unit = offset / np.where(dist > 0, dist, 1.0)[..., None]
    i, j = np.nonzero(dist == 0)
    unit[i, j] = np.where((i < j)[:, None], [-1.0, 0.0], [1.0, 0.0])
    shift = (0.5 * overlap[..., None] * unit).sum(axis=1)
    pos[rows] = np.clip(p + shift, low, high)


def nearest_pairs(
    seeker_pos: np.ndarray, target_pos: np.ndarray, reach: float
) -> tuple[np.ndarray, np.ndarray]:
    """Match seekers to targets that touch them, nearest first.

    Each seeker goes for its nearest target within `reach` of its center, and each target
    goes to the nearest seeker going for it. On equal distances the lower index wins: the
    lower target for a seeker, the lower seeker for a target. A seeker that loses its target
    gets nothing. Eating (critters and apples) and catching (foxes and critters) both follow
    this rule.

    Returns the winning seekers and their targets, as indices into the two arrays.
    """
    empty = np.empty(0, dtype=np.intp)
    if len(seeker_pos) == 0 or len(target_pos) == 0:
        return empty, empty

    offset = target_pos[None, :, :] - seeker_pos[:, None, :]
    dist = np.hypot(offset[..., 0], offset[..., 1])
    dist[dist > reach] = np.inf
    choice = dist.argmin(axis=1)
    best = dist[np.arange(len(seeker_pos)), choice]
    seeker = np.flatnonzero(np.isfinite(best))
    if seeker.size == 0:
        return empty, empty
    target, d = choice[seeker], best[seeker]

    order = np.lexsort((seeker, d, target))  # by target, then distance, then seeker
    seeker, target = seeker[order], target[order]
    _, first = np.unique(target, return_index=True)
    return seeker[first], target[first]


def eat(
    pos: np.ndarray,
    alive: np.ndarray,
    energy: np.ndarray,
    max_energy: np.ndarray,
    energy_per_apple: np.ndarray,
    apples_eaten: np.ndarray,
    apple_pos: np.ndarray,
    apple_active: np.ndarray,
    reach: float,
) -> np.ndarray:
    """Resolve eating in place and return the apple slots that were eaten.

    A living critter below its maximum energy may eat an apple within `reach` of its center.
    Who eats which apple follows `nearest_pairs`: ties go to the lower row. Losers eat
    nothing this tick. Energy never goes above the maximum.
    """
    hungry = np.flatnonzero(alive & (energy < max_energy))
    slots = np.flatnonzero(apple_active)
    seekers, targets = nearest_pairs(pos[hungry], apple_pos[slots], reach)
    winners, eaten = hungry[seekers], slots[targets]

    energy[winners] = np.minimum(energy[winners] + energy_per_apple[winners], max_energy[winners])
    apples_eaten[winners] += 1
    return eaten


def _check_genomes(config: FarmConfig, arch: Architecture, genomes: Mapping[str, np.ndarray]):
    names = config.critters.names
    if set(genomes) != set(names):
        raise ValueError(
            f"genomes: expected one array for each species {list(names)}, got {sorted(genomes)}"
        )
    expected = (config.critters.per_species, arch.genome_size)
    for name in names:
        shape = np.shape(genomes[name])
        if shape != expected:
            raise ValueError(
                f"genomes[{name}]: expected {expected[0]} genomes of {expected[1]} genes, "
                f"shape {expected}, got shape {shape}"
            )
