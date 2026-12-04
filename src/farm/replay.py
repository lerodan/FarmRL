"""What a watch window or a snapshot plays: a replay of a run, random brains, or the empty farm.

A `Replay` holds everything needed to play one round and to mark its critters: the
configuration, the genomes, the round seed, which critters are elites, and the rank order the
highlight follows. Every watch mode builds one, so the window, snapshots and (in S8) the video
recorder play rounds the same way. This module never imports pygame.

    generation  one saved generation, by default with its saved round seed, so the replay
                shows exactly the round it was scored on
    level       one of the run's skill levels (see `farm.levels`), the same way
    best mix    every species fields critters from all five levels, with the `best` elites
"""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from farm.config import FarmConfig, RoundConfig
from farm.evolution import ranking
from farm.runs import (
    LEVELS,
    NotARunError,
    Run,
    SavedGeneration,
    describe_generations,
    load_run,
)
from farm.sim.critters import random_population
from farm.sim.world import World

MIX_SALT = 0x6D69_7865
"""Mixed into the generators that draw the critters of the best mix."""


class ReplayError(ValueError):
    """The replay cannot be built from the run as it is on disk."""


@dataclass(frozen=True, eq=False)
class Replay:
    """One round to watch. Arrays are in genome order, which is the world's row order."""

    config: FarmConfig
    seed: int
    genomes: Mapping[str, np.ndarray] | None
    """Genomes per species, or None for the empty farm."""
    label: str | None
    """What the HUD says is playing: `gen 25`, `gen 25 (ok)` or `best mix`; None outside runs."""
    caption: str
    """The window title."""
    elite: np.ndarray
    """Which critters wear a star."""
    rank: np.ndarray
    """Position of each critter in its species' rank order, 0 first."""

    def new_world(self) -> World:
        """The round at tick 0. Every call gives an identical world."""
        return World(self.config, self.seed, self.genomes)


def empty(config: FarmConfig, seed: int) -> Replay:
    """The farm with apples only."""
    none = np.empty(0)
    return Replay(config, seed, None, None, f"Farm — empty farm (seed {seed})", none, none)


def random_brains(config: FarmConfig, seed: int) -> Replay:
    """Generation-0 brains drawn from `seed`. No elites; rank order is genome order."""
    per_species, species = config.critters.per_species, len(config.critters.names)
    return Replay(
        config,
        seed,
        random_population(config, seed),
        None,
        f"Farm — random brains (seed {seed})",
        np.zeros(per_species * species, dtype=bool),
        np.tile(np.arange(per_species), species),
    )


NO_TICK_CAP = 2**31 - 1
"""The tick cap of a round played until every critter is dead: about two years at 30 ticks
per second, the largest tick a critter record holds."""


def until_all_dead(replay: Replay) -> Replay:
    """The same round, played until no critter is left: no tick cap, and no end while any
    critter is alive. Up to the tick the original round ended, it plays exactly the same.
    """
    config = replace(replay.config, round=RoundConfig(max_ticks=NO_TICK_CAP, end_alive=0))
    return replace(replay, config=config, caption=f"{replay.caption} — until all dead")


def open_run(path: Path) -> Run:
    try:
        return load_run(path)
    except NotARunError as error:
        raise ReplayError(str(error)) from None


def generation(run: Run, number: int | str, seed: int | None = None) -> Replay:
    """Generation `number` of the run, or its last available generation for `"last"`.

    A generation is available from its file in `generations/` or, when that folder is gone,
    from a level file that holds it.
    """
    available = run.available_generations()
    if number == "last":
        if not available:
            raise ReplayError(f"no generation is saved in {run.path}")
        number = available[-1]
    if number not in available:
        raise ReplayError(
            f"generation {number} is not saved in {run.path} "
            f"(available: {describe_generations(available)})"
        )
    return _from_saved(run, run.generation(number), f"gen {number}", seed)


def level(run: Run, name: str, seed: int | None = None) -> Replay:
    """The run's skill level `name`, a whole generation read from `levels/`."""
    _check_levels(run, [name])
    saved = run.level(name)
    return _from_saved(run, saved, f"gen {saved.generation} ({name})", seed)


def best_mix(run: Run, seed: int | None = None) -> Replay:
    """One round where each species fields critters from all five levels.

    `good`, `ok`, `medium` and `dumb` each give per_species // 5 critters (8 by default), and
    `best` gives the rest: its elites first, then others of its generation. All but the
    elites are drawn at random, the same way every time for the same run. Within a species,
    rows go from `best` to `dumb`, each level's critters in that level's rank order. Only the
    `best` elites are elites. The default seed is the `best` level's first round seed.
    """
    _check_levels(run, LEVELS)
    config = run.config
    names = config.critters.names
    per_species, elites = config.critters.per_species, config.evolution.elites
    share = per_species // len(LEVELS)
    takes = {name: share for name in LEVELS}
    takes["best"] = per_species - share * (len(LEVELS) - 1)

    saved = {name: run.level(name) for name in LEVELS}
    orders = {name: ranking(config, run.seed, s.generation, s.fitness) for name, s in saved.items()}
    order_of_levels = LEVELS[::-1]  # best, good, ok, medium, dumb

    genomes, elite = {}, []
    for species_index, species in enumerate(names):
        rows, marks = [], []
        for level_name in order_of_levels:
            level_index = LEVELS.index(level_name)
            order = orders[level_name][species]
            take = takes[level_name]
            rng = np.random.default_rng([run.seed, MIX_SALT, level_index, species_index])
            if level_name == "best":
                kept = order[: min(elites, take)]  # the elites, best first
                drawn = rng.choice(order[elites:], size=take - len(kept), replace=False)
            else:
                kept = order[:0]
                drawn = rng.choice(order, size=take, replace=False)
            position = np.empty(len(order), dtype=int)
            position[order] = np.arange(len(order))
            drawn = drawn[np.argsort(position[drawn], kind="stable")]
            chosen = np.concatenate([kept, drawn])
            rows.append(saved[level_name].genomes[species][chosen])
            marks.extend([True] * len(kept) + [False] * len(drawn))
        genomes[species] = np.concatenate(rows)
        elite.extend(marks)

    seed = int(saved["best"].round_seeds[0]) if seed is None else seed
    return Replay(
        config,
        seed,
        genomes,
        "best mix",
        f"Farm — {run.name}: best mix (seed {seed})",
        np.array(elite, dtype=bool),
        np.tile(np.arange(per_species), len(names)),
    )


def highlight_row(world: World, replay: Replay, species: int | None) -> int | None:
    """The critter to highlight: the living one of `species` that comes first in rank order.

    None when the highlight is off (`species` is None), the world has no critters, or the
    species has no critter alive.
    """
    c = world.critters
    if species is None or c is None:
        return None
    rows = np.flatnonzero((c.species == species) & c.alive)
    if rows.size == 0:
        return None
    return int(rows[np.argmin(replay.rank[rows])])


def _from_saved(run: Run, saved: SavedGeneration, label: str, seed: int | None) -> Replay:
    """A replay of a saved generation, with its elites and rank order from its ranking."""
    config = run.config
    per_species, elites = config.critters.per_species, config.evolution.elites
    orders = ranking(config, run.seed, saved.generation, saved.fitness)
    rank, elite = [], []
    for species in config.critters.names:
        position = np.empty(per_species, dtype=int)
        position[orders[species]] = np.arange(per_species)
        rank.append(position)
        elite.append(position < elites)
    seed = int(saved.round_seeds[0]) if seed is None else seed
    return Replay(
        config,
        seed,
        saved.genomes,
        label,
        f"Farm — {run.name}: {label} (seed {seed})",
        np.concatenate(elite),
        np.concatenate(rank),
    )


def _check_levels(run: Run, names) -> None:
    for name in names:
        if name not in LEVELS:
            raise ReplayError(f"unknown level {name!r}, expected one of {list(LEVELS)}")
        if not run.level_path(name).is_file():
            raise ReplayError(
                f"{run.path} has no {name!r} level: run `farm levels --run {run.path}` "
                "to write the levels"
            )
