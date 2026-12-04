"""The directory a training run writes, and reading it back (docs/PRD.md section 7).

    runs/<YYYYMMDD-HHMMSS>_<name>/
      config.json               every parameter used, the run seed, generations, name
      metrics.csv               one row per generation per species
      generations/gen_0000.npz  genomes per species as they played, fitness, round seeds,
                                and every critter's result in every round
      best.npz                  the elites of each species in the last finished generation
      levels/1_dumb.npz ...     five generations from clueless to evolved, copied whole
      levels/5_best.npz         (see `farm.levels`)

Everything after a generation is written before the next one starts, so an interrupted run
keeps every finished generation. This module needs only numpy and the configuration, so
replays, evaluations and charts can read a run without the training code.
"""

import csv
import json
import os
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import astuple, dataclass
from datetime import datetime
from pathlib import Path

import numpy as np

from farm.config import FarmConfig

NAME_PATTERN = re.compile(r"[A-Za-z0-9._-]+")
"""Allowed run names: they become part of a directory name."""

METRICS_HEADER = (
    "generation",
    "species",
    "best_fitness",
    "mean_fitness",
    "median_fitness",
    "mean_apples",
    "caught",
    "starved",
    "round_ticks",
)


class RunExistsError(FileExistsError):
    """The run directory already exists. Nothing was written."""


class NotARunError(FileNotFoundError):
    """The directory is not a run: it has no `config.json`."""


def check_name(name: str) -> str:
    if not NAME_PATTERN.fullmatch(name):
        raise ValueError(f"run name {name!r}: use only letters, digits, '.', '_' and '-'")
    return name


def run_dir_name(name: str, started: datetime) -> str:
    return f"{started:%Y%m%d-%H%M%S}_{check_name(name)}"


LEVELS = ("dumb", "medium", "ok", "good", "best")
"""Skill level names, from the least to the most evolved (see `farm.levels`)."""


def generation_file(generation: int) -> str:
    return f"gen_{generation:04d}.npz"


def level_file(name: str) -> str:
    """The file name of a level inside `levels/`: `1_dumb.npz` to `5_best.npz`."""
    if name not in LEVELS:
        raise ValueError(f"unknown level {name!r}, expected one of {list(LEVELS)}")
    return f"{LEVELS.index(name) + 1}_{name}.npz"


class RunWriter:
    """Creates a run directory and writes each generation into it as it finishes."""

    def __init__(
        self, path: Path, config: FarmConfig, seed: int, generations: int, name: str
    ) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self.path.mkdir()
        except FileExistsError:
            raise RunExistsError(f"run directory already exists: {self.path}") from None
        (self.path / "generations").mkdir()
        info = {"name": name, "seed": seed, "generations": generations, "config": config.to_dict()}
        (self.path / "config.json").write_text(json.dumps(info, indent=2) + "\n")
        (self.path / "metrics.csv").write_text(",".join(METRICS_HEADER) + "\n")

    def save_generation(
        self,
        generation: int,
        genomes: Mapping[str, np.ndarray],
        fitness: Mapping[str, np.ndarray],
        round_seeds: Sequence[int],
        rounds: Sequence,
    ) -> None:
        """Save a generation: genomes as they played, fitness, seeds and round results.

        `rounds` are the generation's round results (`RoundResult`), in seed order.
        """
        arrays = _species_arrays(genomes, fitness)
        arrays.update(
            generation=np.int64(generation),
            round_seeds=np.array(round_seeds, dtype=np.int64),
            ticks_alive=np.stack([r.ticks_alive for r in rounds]).astype(np.int32),
            apples_eaten=np.stack([r.apples_eaten for r in rounds]).astype(np.int32),
            outcome=np.stack([r.outcome for r in rounds]).astype(np.int8),
        )
        _save_npz(self.path / "generations" / generation_file(generation), arrays)

    def save_best(
        self,
        generation: int,
        genomes: Mapping[str, np.ndarray],
        fitness: Mapping[str, np.ndarray],
    ) -> None:
        """Replace `best.npz` with the elites of `generation`."""
        arrays = _species_arrays(genomes, fitness)
        arrays["generation"] = np.int64(generation)
        _save_npz(self.path / "best.npz", arrays)

    def append_metrics(self, rows: Iterable) -> None:
        """Append one CSV row per `SpeciesMetrics`, in one write."""
        lines = [",".join(_csv_value(v) for v in astuple(row)) + "\n" for row in rows]
        with (self.path / "metrics.csv").open("a") as file:
            file.write("".join(lines))
            file.flush()


@dataclass(frozen=True, eq=False)
class SavedGeneration:
    generation: int
    names: tuple[str, ...]
    genomes: dict[str, np.ndarray]
    fitness: dict[str, np.ndarray]
    round_seeds: np.ndarray
    ticks_alive: np.ndarray
    """Shape (rounds, critters), genome order."""
    apples_eaten: np.ndarray
    outcome: np.ndarray


@dataclass(frozen=True, eq=False)
class SavedBest:
    generation: int
    names: tuple[str, ...]
    genomes: dict[str, np.ndarray]
    fitness: dict[str, np.ndarray]


@dataclass(frozen=True, eq=False)
class Run:
    """A run directory, opened for reading."""

    path: Path
    config: FarmConfig
    seed: int
    name: str
    generations: int
    """Generations requested; see `generations_saved` for those that finished."""

    @property
    def generations_saved(self) -> list[int]:
        files = sorted((self.path / "generations").glob("gen_*.npz"))
        return [int(f.stem.removeprefix("gen_")) for f in files]

    def available_generations(self) -> list[int]:
        """Generations that can be read: those in `generations/`, and those a level file holds.

        A run whose `generations/` folder was deleted keeps the generations of its levels.
        """
        return sorted(set(self.generations_saved) | set(self._level_generations().values()))

    def generation(self, generation: int) -> SavedGeneration:
        """A generation, from its file in `generations/` or, when that file is gone, from the
        first level file that holds it (FileNotFoundError if neither exists)."""
        path = self.path / "generations" / generation_file(generation)
        if not path.is_file():
            for name, held in self._level_generations().items():
                if held == generation:
                    path = self.level_path(name)
                    break
        return load_generation_file(path)

    def _level_generations(self) -> dict[str, int]:
        """The generation each level file holds, by level name, for the level files present."""
        held = {}
        for name in LEVELS:
            path = self.level_path(name)
            if path.is_file():
                with np.load(path) as data:
                    held[name] = int(data["generation"])
        return held

    def level_path(self, name: str) -> Path:
        return self.path / "levels" / level_file(name)

    def level(self, name: str) -> SavedGeneration:
        """A skill level: a whole generation, read from `levels/` (FileNotFoundError if absent)."""
        return load_generation_file(self.level_path(name))

    def mean_fitness(self) -> np.ndarray:
        """Mean fitness from `metrics.csv`, shape (species, generations), species in
        configuration order, for generations 0 to the last finished one."""
        names = self.config.critters.names
        with (self.path / "metrics.csv").open() as file:
            rows = list(csv.DictReader(file))
        generations = 1 + max((int(row["generation"]) for row in rows), default=-1)
        mean = np.full((len(names), generations), np.nan)
        for row in rows:
            mean[names.index(row["species"]), int(row["generation"])] = float(row["mean_fitness"])
        if np.isnan(mean).any():
            raise ValueError(f"{self.path / 'metrics.csv'} is missing rows")
        return mean

    def best(self) -> SavedBest:
        with np.load(self.path / "best.npz") as data:
            names = _names(data)
            return SavedBest(
                generation=int(data["generation"]),
                names=names,
                genomes={n: data[f"genomes_{n}"] for n in names},
                fitness={n: data[f"fitness_{n}"] for n in names},
            )


def describe_generations(generations: Sequence[int]) -> str:
    """Sorted generation numbers in a few words: `0 to 49`, `0, 18, 25` or `0 to 10, 18`.

    Three or more consecutive numbers collapse into a range.
    """
    if not generations:
        return "none"
    parts, start = [], 0
    for i in range(1, len(generations) + 1):
        if i < len(generations) and generations[i] == generations[i - 1] + 1:
            continue
        first, last = generations[start], generations[i - 1]
        if last - first >= 2:
            parts.append(f"{first} to {last}")
        else:
            parts.extend(str(g) for g in generations[start:i])
        start = i
    return ", ".join(parts)


def load_generation_file(path: Path) -> SavedGeneration:
    """Read a generation file, or a level file, which holds the same arrays."""
    with np.load(path) as data:
        names = _names(data)
        return SavedGeneration(
            generation=int(data["generation"]),
            names=names,
            genomes={n: data[f"genomes_{n}"] for n in names},
            fitness={n: data[f"fitness_{n}"] for n in names},
            round_seeds=data["round_seeds"],
            ticks_alive=data["ticks_alive"],
            apples_eaten=data["apples_eaten"],
            outcome=data["outcome"],
        )


def load_run(path: Path) -> Run:
    """Open a run directory written by `farm train`."""
    path = Path(path)
    if not (path / "config.json").is_file():
        raise NotARunError(f"not a run directory, it has no config.json: {path}")
    info = json.loads((path / "config.json").read_text())
    return Run(
        path=path,
        config=FarmConfig.from_dict(info["config"]),
        seed=int(info["seed"]),
        name=str(info["name"]),
        generations=int(info["generations"]),
    )


def _species_arrays(
    genomes: Mapping[str, np.ndarray], fitness: Mapping[str, np.ndarray]
) -> dict[str, np.ndarray]:
    arrays = {"species_names": np.array(list(genomes), dtype=np.str_)}
    for name in genomes:
        arrays[f"genomes_{name}"] = np.asarray(genomes[name], dtype=np.float32)
        arrays[f"fitness_{name}"] = np.asarray(fitness[name], dtype=np.float64)
    return arrays


def _names(data) -> tuple[str, ...]:
    return tuple(str(n) for n in data["species_names"])


def _save_npz(path: Path, arrays: Mapping[str, np.ndarray]) -> None:
    """Write to a temporary file, then rename it into place: never a half-written file."""
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("wb") as file:
        np.savez(file, **arrays)
    os.replace(temporary, path)


def _csv_value(value) -> str:
    return f"{value:.10g}" if isinstance(value, float) else str(value)
