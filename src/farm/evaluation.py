"""Measuring how long the critters of a run's generations live (docs/PRD.md section 11).

`farm eval` plays each listed generation alone on the farm, exactly as in training: all of
its genomes, the run's own configuration, one round per evaluation seed. Evaluation seeds
come from a stream of their own, so every run and every generation is measured on the same
rounds, and training never plays them. The improvement of a species is the mean lifetime of
the last listed generation over that of the first; success criterion S1 asks for 3 or more
for every species.

This module needs only numpy: it never loads pygame.
"""

import csv
from collections.abc import Iterable, Sequence
from dataclasses import astuple, dataclass, fields
from pathlib import Path

import numpy as np

from farm.evolution import Evaluation, FarmEnvironment
from farm.runs import Run, describe_generations
from farm.sim.round import Outcome, RoundResult

EVAL_SALT = 0x6576_616C
"""Mixed into every evaluation seed, so they never follow the training round seeds."""

CRITERION = 3.0
"""Criterion S1: the last generation must live at least this many times longer."""


class EvaluationError(ValueError):
    """The evaluation cannot run on the run as it is on disk."""


def eval_seed(index: int) -> int:
    """The evaluation seed number `index`, the same for every run."""
    sequence = np.random.SeedSequence([EVAL_SALT, index])
    return int(sequence.generate_state(1)[0])


def eval_seeds(count: int) -> list[int]:
    """The first `count` evaluation seeds: more seeds extend the same list."""
    return [eval_seed(k) for k in range(count)]


@dataclass(frozen=True)
class SpeciesEvaluation:
    """How one species of one generation did over the evaluation rounds. One CSV row."""

    generation: int
    species: str
    seeds: int
    mean_life_ticks: float
    """Ticks alive, averaged over every critter of the species in every round."""
    life_std_ticks: float
    """Standard deviation, across rounds, of each round's mean ticks alive."""
    mean_apples: float
    """Apples eaten per critter per round."""
    caught: float
    """Critters caught by a fox, per round."""
    starved: float
    """Critters that starved, per round."""
    alive: float
    """Critters alive at the end of the round, per round."""
    round_ticks: float
    """Round length in ticks, per round."""


CSV_HEADER = tuple(f.name for f in fields(SpeciesEvaluation))


@dataclass(frozen=True)
class Improvement:
    """How much longer a species lives in the last listed generation than in the first."""

    species: str
    first: int
    last: int
    ratio: float

    @property
    def met(self) -> bool:
        return self.ratio >= CRITERION


def resolve_generations(run: Run, generations: Sequence[int | str]) -> list[int]:
    """The generation numbers to evaluate, in the order given, with `last` resolved.

    Raises `EvaluationError` naming every generation that is not available.
    """
    available = run.available_generations()
    if not available:
        raise EvaluationError(f"no generation is saved in {run.path}")
    resolved = [available[-1] if g == "last" else int(g) for g in generations]
    missing = [g for g in resolved if g not in available]
    if missing:
        names = ", ".join(str(g) for g in dict.fromkeys(missing))
        noun = "generation" if len(set(missing)) == 1 else "generations"
        raise EvaluationError(
            f"{noun} {names} not saved in {run.path} (available: {describe_generations(available)})"
        )
    return resolved


def evaluate_generation(run: Run, generation: int, seeds: int) -> list[SpeciesEvaluation]:
    """Play `generation` alone on the first `seeds` evaluation rounds; one row per species."""
    saved = run.generation(generation)
    evaluation = FarmEnvironment(run.config).evaluate(saved.genomes, eval_seeds(seeds))
    return summarize(generation, evaluation)


def evaluate_run(run: Run, generations: Sequence[int], seeds: int) -> list[SpeciesEvaluation]:
    """Every listed generation, in order: the rows `farm eval` prints."""
    return [row for g in generations for row in evaluate_generation(run, g, seeds)]


def summarize(generation: int, evaluation: Evaluation) -> list[SpeciesEvaluation]:
    """The rows of one generation, from the results of its evaluation rounds."""
    rounds = evaluation.rounds
    rows = []
    for name in evaluation.names:
        block = evaluation.of_species(name)
        life = np.array([r.ticks_alive[block].mean() for r in rounds])
        rows.append(
            SpeciesEvaluation(
                generation=generation,
                species=name,
                seeds=len(rounds),
                mean_life_ticks=float(life.mean()),
                life_std_ticks=float(life.std()),
                mean_apples=float(np.mean([r.apples_eaten[block].mean() for r in rounds])),
                caught=_per_round(rounds, block, Outcome.CAUGHT),
                starved=_per_round(rounds, block, Outcome.STARVED),
                alive=_per_round(rounds, block, Outcome.SURVIVED),
                round_ticks=float(np.mean([r.end_tick for r in rounds])),
            )
        )
    return rows


def improvements(rows: Sequence[SpeciesEvaluation]) -> list[Improvement]:
    """Per species, the last listed generation's mean lifetime over the first's.

    Empty when fewer than two different generations were evaluated.
    """
    generations = list(dict.fromkeys(row.generation for row in rows))
    if len(generations) < 2:
        return []
    first, last = generations[0], generations[-1]
    life = {(row.generation, row.species): row.mean_life_ticks for row in rows}
    species = list(dict.fromkeys(row.species for row in rows))
    return [
        Improvement(name, first, last, life[(last, name)] / life[(first, name)]) for name in species
    ]


def header_lines(run: Run, seeds: int) -> list[str]:
    noun = "seed" if seeds == 1 else "seeds"
    return [
        f"eval: {run.path}, {seeds} {noun}",
        f"{'gen':>4}  {'species':<8}  {'life (s)':<13}  {'apples':>6}  {'caught':>6}"
        f"  {'starved':>7}  {'alive':>5}  {'round (s)':>9}",
    ]


def row_line(row: SpeciesEvaluation, ticks_per_second: int) -> str:
    """One printed row; times in seconds."""
    mean, std = row.mean_life_ticks / ticks_per_second, row.life_std_ticks / ticks_per_second
    life = f"{mean:5.1f} ± {std:.1f}"
    return (
        f"{row.generation:>4}  {row.species:<8}  {life:<13}  {row.mean_apples:6.2f}"
        f"  {row.caught:6.1f}  {row.starved:7.1f}  {row.alive:5.1f}"
        f"  {row.round_ticks / ticks_per_second:9.1f}"
    )


def improvement_lines(found: Sequence[Improvement]) -> list[str]:
    """The improvement of each species, then whether criterion S1 is met for every species."""
    if not found:
        return []
    width = max(len(i.species) for i in found)
    lines = [
        f"improvement, gen {found[0].first} to {found[0].last} "
        f"(criterion S1: ×{CRITERION:g} for every species):"
    ]
    for i in found:
        verdict = "met" if i.met else "not met"
        lines.append(f"  {i.species:<{width}}  ×{i.ratio:.2f}  {verdict}")
    missed = [i.species for i in found if not i.met]
    if missed:
        lines.append(f"criterion S1: not met for {', '.join(missed)}")
    else:
        lines.append("criterion S1: met for every species")
    return lines


def write_csv(path: Path, rows: Iterable[SpeciesEvaluation]) -> None:
    """The evaluation as CSV: a header, then one row per generation per species."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(CSV_HEADER)
        for row in rows:
            writer.writerow(_csv_value(v) for v in astuple(row))


def read_csv(path: Path) -> list[SpeciesEvaluation]:
    """Rows written by `write_csv`."""
    with Path(path).open() as file:
        return [
            SpeciesEvaluation(
                generation=int(row["generation"]),
                species=row["species"],
                seeds=int(row["seeds"]),
                **{
                    name: float(row[name])
                    for name in CSV_HEADER
                    if name not in ("generation", "species", "seeds")
                },
            )
            for row in csv.DictReader(file)
        ]


def _per_round(rounds: Sequence[RoundResult], block: slice, outcome: Outcome) -> float:
    return float(np.mean([np.count_nonzero(r.outcome[block] == outcome) for r in rounds]))


def _csv_value(value) -> str:
    return f"{value:.10g}" if isinstance(value, float) else str(value)
