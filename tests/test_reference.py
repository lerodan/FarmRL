"""The reference run kept in `reference/` (spec `reference-run`).

These tests fail when a change alters the default configuration or the simulation. That is the
signal to train the reference run again, with the commands in the README.
"""

import csv
from pathlib import Path

import numpy as np
import pytest

from farm import evaluation as ev
from farm import replay
from farm.config import FarmConfig
from farm.runs import LEVELS, level_file, load_run
from tests.test_replay import assert_reproduces, play

REFERENCE = Path(__file__).resolve().parents[1] / "reference"
MILESTONES = (10, 50)
"""The generations kept in `reference/generations/`, for the milestone videos."""


def test_files_of_the_reference_run():
    for name in ("config.json", "metrics.csv", "best.npz", "eval.csv"):
        assert (REFERENCE / name).is_file(), name
    levels = sorted(p.name for p in (REFERENCE / "levels").iterdir())
    assert levels == sorted(level_file(name) for name in LEVELS)
    generations = sorted(p.name for p in (REFERENCE / "generations").iterdir())
    assert generations == [f"gen_{g:04d}.npz" for g in MILESTONES]


def test_same_configuration_as_the_defaults():
    assert load_run(REFERENCE).config == FarmConfig()


def test_every_species_lives_3_times_longer():
    run = load_run(REFERENCE)
    rows = ev.read_csv(REFERENCE / "eval.csv")
    assert {row.generation for row in rows} == {0, run.available_generations()[-1]}
    assert {row.seeds for row in rows} == {10}
    found = ev.improvements(rows)
    assert [i.species for i in found] == list(run.config.critters.names)
    assert all(i.met for i in found), ev.improvement_lines(found)


def test_the_best_level_still_replays():
    run = load_run(REFERENCE)
    assert_reproduces(play(replay.level(run, "best")), run.level("best"))


@pytest.mark.parametrize("generation", MILESTONES)
def test_milestone_fitness_agrees_with_the_metrics(generation):
    run = load_run(REFERENCE)
    saved = run.generation(generation)
    with open(REFERENCE / "metrics.csv", newline="") as f:
        rows = {r["species"]: r for r in csv.DictReader(f) if int(r["generation"]) == generation}
    assert set(rows) == set(saved.names)
    for name in saved.names:
        fitness = saved.fitness[name]
        assert fitness.max() == pytest.approx(float(rows[name]["best_fitness"]))
        assert fitness.mean() == pytest.approx(float(rows[name]["mean_fitness"]))
        assert np.median(fitness) == pytest.approx(float(rows[name]["median_fitness"]))


@pytest.mark.parametrize("generation", MILESTONES)
def test_the_milestones_still_replay(generation):
    run = load_run(REFERENCE)
    assert_reproduces(play(replay.generation(run, generation)), run.generation(generation))
