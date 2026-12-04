"""The reference run kept in `reference/` (spec `reference-run`).

These tests fail when a change alters the default configuration or the simulation. That is the
signal to train the reference run again, with the commands in the README.
"""

from pathlib import Path

from farm import evaluation as ev
from farm import replay
from farm.config import FarmConfig
from farm.runs import LEVELS, level_file, load_run
from tests.test_replay import assert_reproduces, play

REFERENCE = Path(__file__).resolve().parents[1] / "reference"


def test_files_of_the_reference_run():
    for name in ("config.json", "metrics.csv", "best.npz", "eval.csv"):
        assert (REFERENCE / name).is_file(), name
    levels = sorted(p.name for p in (REFERENCE / "levels").iterdir())
    assert levels == sorted(level_file(name) for name in LEVELS)
    assert not (REFERENCE / "generations").exists()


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
