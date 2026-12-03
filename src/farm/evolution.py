"""The evolution loop that `farm train` runs (docs/PRD.md section 3, Terms; sections 6 and 7).

Each generation, the farm, seen as an environment, plays the generation's rounds and scores
every critter; then each species breeds its next generation with the genetic algorithm,
from its own genomes and fitness only. The genetic algorithm never sees the farm, and this
loop reaches the farm only through `FarmEnvironment.evaluate`.

Every random choice comes from the run seed: generation 0, each round's seed, and each
species' breeding, so the same configuration and run seed give the same run.
"""

import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from farm.config import FarmConfig
from farm.levels import choose_and_write_levels, levels_line
from farm.neuro.genetic import next_generation, rank
from farm.runs import RunWriter, load_run
from farm.sim.critters import random_population
from farm.sim.round import Outcome, RoundResult, play_round

ROUND_SALT = 0x726F_756E
"""Mixed into every round seed, so round seeds never collide with other streams."""

BREEDING_SALT = 0x6272_6564
"""Mixed into every breeding generator."""

Genomes = Mapping[str, np.ndarray]
"""Genomes per species name, each of shape (per_species, genome_size)."""


def round_seed(run_seed: int, generation: int, round_index: int) -> int:
    """The seed of one round of a run: the same three numbers always give the same seed."""
    sequence = np.random.SeedSequence([run_seed, ROUND_SALT, generation, round_index])
    return int(sequence.generate_state(1)[0])


def round_seeds(run_seed: int, generation: int, rounds: int) -> list[int]:
    return [round_seed(run_seed, generation, r) for r in range(rounds)]


def first_generation(config: FarmConfig, run_seed: int) -> dict[str, np.ndarray]:
    """Generation 0: the same random brains as `farm watch --random --seed <run_seed>`."""
    return random_population(config, run_seed)


@dataclass(frozen=True, eq=False)
class Evaluation:
    """How one generation scored. Arrays are in genome order, species blocks in config order."""

    names: tuple[str, ...]
    species: np.ndarray
    fitness: np.ndarray
    """Ticks alive, averaged over the rounds."""
    rounds: tuple[RoundResult, ...]

    def of_species(self, name: str) -> slice:
        rows = np.flatnonzero(self.species == self.names.index(name))
        return slice(int(rows[0]), int(rows[-1]) + 1)

    def fitness_by_species(self) -> dict[str, np.ndarray]:
        return {name: self.fitness[self.of_species(name)] for name in self.names}


class FarmEnvironment:
    """The farm as the evolution loop sees it: genomes and round seeds in, fitness out."""

    def __init__(self, config: FarmConfig) -> None:
        self.config = config
        self.names = config.critters.names

    def evaluate(self, genomes: Genomes, seeds: Sequence[int]) -> Evaluation:
        """Play one round per seed with the same genomes; fitness is the mean ticks alive."""
        if not seeds:
            raise ValueError("evaluate needs at least one round seed")
        rounds = tuple(play_round(self.config, seed, genomes) for seed in seeds)
        fitness = np.mean([r.ticks_alive for r in rounds], axis=0)
        return Evaluation(self.names, rounds[0].species.copy(), fitness, rounds)


def breeding_rng(run_seed: int, generation: int, species_index: int) -> np.random.Generator:
    """The generator one species breeds with in one generation of a run."""
    return np.random.default_rng([run_seed, BREEDING_SALT, generation, species_index])


def breed(
    config: FarmConfig,
    run_seed: int,
    generation: int,
    genomes: Genomes,
    fitness: Mapping[str, np.ndarray],
) -> dict[str, np.ndarray]:
    """The next generation of every species, each bred from its own genomes and fitness."""
    params = config.evolution.genetic_params()
    bred = {}
    for index, name in enumerate(config.critters.names):
        rng = breeding_rng(run_seed, generation, index)
        bred[name] = next_generation(genomes[name], fitness[name], rng, params)
    return bred


def ranking(
    config: FarmConfig, run_seed: int, generation: int, fitness: Mapping[str, np.ndarray]
) -> dict[str, np.ndarray]:
    """Per species, its genome indices best first, exactly as `breed` ranked them.

    `next_generation` ranks first, with a fresh breeding generator, so ranking with a new copy
    of that generator gives the same order, ties included. Its first `evolution.elites`
    entries are the generation's elites: the genomes the next generation starts with, and,
    for the last generation of a run, the genomes in `best.npz`.
    """
    return {
        name: rank(fitness[name], breeding_rng(run_seed, generation, index))
        for index, name in enumerate(config.critters.names)
    }


@dataclass(frozen=True)
class SpeciesMetrics:
    """One row of `metrics.csv`: how a species did in one generation."""

    generation: int
    species: str
    best_fitness: float
    mean_fitness: float
    median_fitness: float
    mean_apples: float
    """Apples eaten per critter per round."""
    caught: float
    """Critters caught by a fox, per round."""
    starved: float
    """Critters that starved, per round."""
    round_ticks: float
    """Round length in ticks, per round."""

    def stats_line(self) -> str:
        """The line `farm train` prints for this species and generation."""
        return (
            f"gen {self.generation:4d}  {self.species:<7}"
            f" best {self.best_fitness:7.1f}  mean {self.mean_fitness:7.1f}"
            f"  median {self.median_fitness:7.1f}  apples {self.mean_apples:5.2f}"
            f"  caught {self.caught:3g}  starved {self.starved:3g}  ticks {self.round_ticks:5g}"
        )


def species_metrics(generation: int, evaluation: Evaluation) -> list[SpeciesMetrics]:
    """The metrics of every species in one generation, averaged over its rounds."""
    rows = []
    for name in evaluation.names:
        block = evaluation.of_species(name)
        fitness = evaluation.fitness[block]
        rounds = evaluation.rounds
        rows.append(
            SpeciesMetrics(
                generation=generation,
                species=name,
                best_fitness=float(fitness.max()),
                mean_fitness=float(fitness.mean()),
                median_fitness=float(np.median(fitness)),
                mean_apples=float(np.mean([r.apples_eaten[block].mean() for r in rounds])),
                caught=_per_round(rounds, block, Outcome.CAUGHT),
                starved=_per_round(rounds, block, Outcome.STARVED),
                round_ticks=float(np.mean([r.end_tick for r in rounds])),
            )
        )
    return rows


def _per_round(rounds: Sequence[RoundResult], block: slice, outcome: Outcome) -> float:
    return float(np.mean([np.count_nonzero(r.outcome[block] == outcome) for r in rounds]))


@dataclass(frozen=True)
class TrainingSummary:
    generations: int
    """Generations that finished and were saved."""
    rounds: int
    """Rounds played, including those of an interrupted generation."""
    seconds: float
    """Time spent playing rounds."""
    interrupted: bool = False

    @property
    def seconds_per_round(self) -> float:
        return self.seconds / self.rounds if self.rounds else 0.0


def train(
    config: FarmConfig,
    generations: int,
    run_seed: int,
    run_dir: Path,
    name: str,
    report: Callable[[str], None] = print,
    environment: FarmEnvironment | None = None,
) -> TrainingSummary:
    """Run the evolution loop for `generations` generations, saving each one in `run_dir`.

    `report` gets the run directory, one stats line per species per generation, then at the
    end the skill levels (which are written to the run's `levels/`) and the time per round.
    If the user interrupts (Ctrl+C), the finished generations stay saved, their levels are
    written, and the summary says the run was interrupted.
    """
    config.check_trainable()
    run = RunWriter(run_dir, config, run_seed, generations, name)
    report(f"run directory: {run.path}")
    env = environment or FarmEnvironment(config)
    elites = config.evolution.elites
    rounds_per_generation = config.evolution.rounds_per_generation

    genomes = first_generation(config, run_seed)
    finished, rounds, seconds = 0, 0, 0.0
    try:
        for generation in range(generations):
            seeds = round_seeds(run_seed, generation, rounds_per_generation)
            start = time.perf_counter()
            rounds += len(seeds)
            evaluation = env.evaluate(genomes, seeds)
            seconds += time.perf_counter() - start

            fitness = evaluation.fitness_by_species()
            bred = breed(config, run_seed, generation, genomes, fitness)
            metrics = species_metrics(generation, evaluation)

            run.save_generation(generation, genomes, fitness, seeds, evaluation.rounds)
            run.save_best(
                generation,
                {name: bred[name][:elites] for name in bred},
                {name: np.sort(fitness[name])[::-1][:elites] for name in bred},
            )
            run.append_metrics(metrics)
            for row in metrics:
                report(row.stats_line())
            finished = generation + 1
            genomes = bred
    except KeyboardInterrupt:
        if finished:
            _write_levels(run.path, report)
        report(f"stopped: {_count(finished, 'generation')} finished, saved in {run.path}")
        return TrainingSummary(finished, rounds, seconds, interrupted=True)

    summary = TrainingSummary(finished, rounds, seconds)
    _write_levels(run.path, report)
    report(
        f"{_count(finished, 'generation')}, {_count(rounds, 'round')} in {seconds:.1f} s: "
        f"{summary.seconds_per_round:.2f} s per round"
    )
    return summary


def _write_levels(run_dir: Path, report: Callable[[str], None]) -> None:
    """Choose the run's skill levels from its finished generations, save them, report them."""
    report(levels_line(choose_and_write_levels(load_run(run_dir))))


def _count(n: int, noun: str) -> str:
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"
