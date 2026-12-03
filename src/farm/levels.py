"""The five skill levels of a run: generations from clueless to evolved, kept for watching.

    dumb    generation 0: random brains
    medium  the first generation whose learning progress reaches 25%
    ok      ... reaches 50%
    good    ... reaches 75%
    best    the last finished generation, whose elites are in best.npz

Progress follows each species' mean fitness, smoothed over nearby generations so one lucky
or unlucky round does not pick the level, and is averaged over the species that gained.
Levels are copies of whole generation files in `levels/`, so they can be kept and replayed
after the run's `generations/` folder is deleted. This module needs only numpy and the run
files: no simulation and no pygame.
"""

import os
import shutil
from collections.abc import Sequence
from pathlib import Path

import numpy as np

from farm.runs import LEVELS, Run, generation_file

TARGETS = (0.25, 0.5, 0.75)
"""The learning progress that `medium`, `ok` and `good` reach first."""

HALF_WINDOW = 4
"""The moving average of mean fitness spans this many generations on each side."""


def smooth(values: np.ndarray, half_window: int = HALF_WINDOW) -> np.ndarray:
    """Moving average along the last axis over [g - half_window, g + half_window], clipped at
    both ends of the array."""
    values = np.asarray(values, dtype=np.float64)
    n = values.shape[-1]
    sums = np.concatenate([np.zeros((*values.shape[:-1], 1)), np.cumsum(values, axis=-1)], axis=-1)
    g = np.arange(n)
    low, high = np.maximum(g - half_window, 0), np.minimum(g + half_window + 1, n)
    return (sums[..., high] - sums[..., low]) / (high - low)


def progress(mean_fitness: np.ndarray) -> np.ndarray | None:
    """The run's learning progress per generation, from 0 at generation 0 to 1 at the last.

    `mean_fitness` has shape (species, generations). A species that did not gain is left out;
    if none gained, there is no progress to follow and the result is None.
    """
    mean = np.asarray(mean_fitness, dtype=np.float64)
    smoothed = smooth(mean)
    base, top = mean[:, :1], smoothed[:, -1:]
    gained = (top > base)[:, 0]
    if not gained.any():
        return None
    per_species = (smoothed[gained] - base[gained]) / (top[gained] - base[gained])
    return per_species.mean(axis=0)


def choose_levels(mean_fitness: np.ndarray) -> tuple[int, ...]:
    """The generation of each level, in `LEVELS` order, from mean fitness of shape
    (species, generations)."""
    last = np.shape(mean_fitness)[-1] - 1
    curve = progress(mean_fitness)
    if curve is None:
        middle = [round(t * last) for t in TARGETS]
    else:
        # The curve ends at exactly 1, so every target is reached; allow for rounding.
        middle = [int(np.argmax(curve >= t - 1e-9)) for t in TARGETS]
    return (0, *middle, last)


def levels_line(generations: Sequence[int]) -> str:
    """The line training and `farm levels` print, e.g. `levels: dumb 0, medium 8, ...`."""
    parts = [f"{name} {g}" for name, g in zip(LEVELS, generations, strict=True)]
    return "levels: " + ", ".join(parts)


class LevelsError(ValueError):
    """The levels cannot be written. Nothing was changed."""


def write_levels(run: Run, generations: Sequence[int]) -> None:
    """Copy the generation of each level into `levels/`, replacing any previous levels.

    Every generation is checked before any file is written: on error nothing changes.
    """
    if len(generations) != len(LEVELS):
        raise LevelsError(f"expected {len(LEVELS)} generations, got {len(generations)}")
    saved = set(run.generations_saved)
    for g in generations:
        if g not in saved:
            raise LevelsError(f"generation {g} is not saved in {run.path}")
    folder = run.path / "levels"
    folder.mkdir(exist_ok=True)
    for name, g in zip(LEVELS, generations, strict=True):
        _copy(run.path / "generations" / generation_file(g), run.level_path(name))


def choose_and_write_levels(run: Run) -> tuple[int, ...]:
    """Choose the levels from the run's metrics and write them; return their generations."""
    mean_fitness = run.mean_fitness()
    if mean_fitness.shape[1] == 0:
        raise LevelsError(f"no generation has finished in {run.path}")
    generations = choose_levels(mean_fitness)
    write_levels(run, generations)
    return generations


def _copy(source: Path, target: Path) -> None:
    """Copy through a temporary file and rename it into place: never a half-written level."""
    temporary = target.with_name(target.name + ".tmp")
    shutil.copyfile(source, temporary)
    os.replace(temporary, target)
