import shutil

import numpy as np
import pytest

from farm.levels import LEVELS, LevelsError, choose_levels, levels_line, smooth, write_levels
from farm.runs import level_file
from tests.test_runs import train_small


def levelled_off(generations: int = 51) -> np.ndarray:
    """Mean fitness that grows by 10 per generation from 100 to 400 at generation 30, then
    stays at 400, for 3 species."""
    curve = 100 + 10 * np.minimum(np.arange(generations), 30)
    return np.tile(curve, (3, 1)).astype(float)


# --- 3.1 choosing the levels ---


def test_level_names_and_files():
    assert LEVELS == ("dumb", "medium", "ok", "good", "best")
    assert [level_file(name) for name in LEVELS] == [
        "1_dumb.npz",
        "2_medium.npz",
        "3_ok.npz",
        "4_good.npz",
        "5_best.npz",
    ]


def test_smoothing_is_clipped_at_both_ends():
    values = np.arange(10, dtype=float)
    smoothed = smooth(values, half_window=2)
    assert smoothed[0] == pytest.approx(np.mean([0, 1, 2]))
    assert smoothed[5] == pytest.approx(5)
    assert smoothed[9] == pytest.approx(np.mean([7, 8, 9]))


def test_a_run_of_one_generation():
    assert choose_levels(np.full((3, 1), 300.0)) == (0, 0, 0, 0, 0)


def test_ends_of_a_run():
    rng = np.random.default_rng(0)
    levels = choose_levels(rng.uniform(100, 900, size=(3, 50)))
    assert (levels[0], levels[-1]) == (0, 49)


def test_learning_that_levels_off():
    assert choose_levels(levelled_off()) == (0, 8, 15, 23, 50)


def test_a_species_that_does_not_learn():
    mean = levelled_off()
    mean[2] = 300  # the mouse
    assert choose_levels(mean) == (0, 8, 15, 23, 50)


def test_flat_run():
    assert choose_levels(np.full((3, 41), 300.0)) == (0, 10, 20, 30, 40)


def test_levels_never_go_backwards():
    rng = np.random.default_rng(1)
    for _ in range(50):
        noisy = levelled_off(80) + rng.normal(0, 80, size=(3, 80))
        levels = choose_levels(noisy)
        assert list(levels) == sorted(levels)


def test_levels_line():
    assert levels_line((0, 8, 15, 23, 50)) == "levels: dumb 0, medium 8, ok 15, good 23, best 50"


# --- 3.2 level files ---


def assert_same_generation(a, b) -> None:
    assert a.generation == b.generation
    assert a.names == b.names
    for field in ("round_seeds", "ticks_alive", "apples_eaten", "outcome"):
        assert np.array_equal(getattr(a, field), getattr(b, field))
    for name in a.names:
        assert np.array_equal(a.genomes[name], b.genomes[name])
        assert np.array_equal(a.fitness[name], b.fitness[name])


def test_mean_fitness_from_the_metrics(tmp_path):
    run, _, _ = train_small(tmp_path, generations=3)
    mean = run.mean_fitness()
    assert mean.shape == (3, 3)
    for g in range(3):
        fitness = run.generation(g).fitness
        expected = [fitness[name].mean() for name in run.config.critters.names]
        assert mean[:, g] == pytest.approx(expected)


def test_a_level_file_holds_its_generation(tmp_path):
    run, _, _ = train_small(tmp_path, generations=3)
    write_levels(run, (0, 1, 1, 2, 2))
    for name, g in zip(LEVELS, (0, 1, 1, 2, 2), strict=True):
        assert_same_generation(run.level(name), run.generation(g))


def test_levels_outlive_the_generation_files(tmp_path):
    run, _, _ = train_small(tmp_path, generations=2)
    write_levels(run, (0, 0, 1, 1, 1))
    expected = run.generation(1)
    shutil.rmtree(run.path / "generations")
    assert_same_generation(run.level("best"), expected)


def test_a_missing_generation_changes_nothing(tmp_path):
    run, _, _ = train_small(tmp_path, generations=2)
    write_levels(run, (0, 0, 1, 1, 1))
    before = {name: run.level_path(name).read_bytes() for name in LEVELS}
    with pytest.raises(LevelsError, match="generation 7"):
        write_levels(run, (0, 1, 1, 1, 7))
    assert {name: run.level_path(name).read_bytes() for name in LEVELS} == before
    assert not list((run.path / "levels").glob("*.tmp"))
