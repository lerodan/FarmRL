import csv
import shutil
from datetime import datetime

import numpy as np
import pytest

from farm.config import (
    ConfigError,
    CritterConfig,
    EvolutionConfig,
    FarmConfig,
    FoxConfig,
    RoundConfig,
)
from farm.evolution import FarmEnvironment, breed, ranking, train
from farm.levels import write_levels
from farm.runs import (
    LEVELS,
    RunExistsError,
    RunWriter,
    check_name,
    describe_generations,
    load_run,
    run_dir_name,
)
from farm.sim.critters import random_population
from farm.sim.round import Outcome, play_round
from tests.test_evolution import SMALL


def train_small(tmp_path, generations=2, seed=0, name="small", config=SMALL, **kwargs):
    lines = []
    summary = train(config, generations, seed, tmp_path / name, name, report=lines.append, **kwargs)
    return load_run(tmp_path / name), lines, summary


def metrics_rows(run) -> list[dict]:
    with (run.path / "metrics.csv").open() as file:
        return list(csv.DictReader(file))


# --- 4.1 the run directory ---


def test_run_directory_name():
    assert run_dir_name("demo", datetime(2026, 12, 2, 14, 30, 5)) == "20261202-143005_demo"


@pytest.mark.parametrize("name", ["../escape", "a/b", "", "two words"])
def test_bad_run_names_are_rejected(name):
    with pytest.raises(ValueError, match="run name"):
        check_name(name)


def test_reading_the_configuration_back(tmp_path):
    config = FarmConfig(foxes=FoxConfig(count=3))
    RunWriter(tmp_path / "run", config, seed=11, generations=50, name="demo")
    run = load_run(tmp_path / "run")
    assert run.config == config
    assert (run.seed, run.generations, run.name) == (11, 50, "demo")
    assert run.generations_saved == []
    assert (tmp_path / "run" / "metrics.csv").read_text() == (
        "generation,species,best_fitness,mean_fitness,median_fitness,mean_apples,"
        "caught,starved,round_ticks\n"
    )


def test_run_directory_already_exists(tmp_path):
    path = tmp_path / "run"
    path.mkdir()
    (path / "notes.txt").write_text("keep me")
    with pytest.raises(RunExistsError, match="already exists"):
        RunWriter(path, FarmConfig(), seed=0, generations=1, name="run")
    assert sorted(p.name for p in path.iterdir()) == ["notes.txt"]
    assert (path / "notes.txt").read_text() == "keep me"


def test_generation_file_contents(tmp_path):
    config = FarmConfig()
    genomes = random_population(config, 0)
    evaluation = FarmEnvironment(config).evaluate(genomes, [123])
    writer = RunWriter(tmp_path / "run", config, seed=0, generations=1, name="run")
    writer.save_generation(0, genomes, evaluation.fitness_by_species(), [123], evaluation.rounds)

    saved = load_run(tmp_path / "run").generation(0)
    assert saved.generation == 0
    assert saved.names == ("bird", "rabbit", "mouse")
    for name in saved.names:
        assert saved.genomes[name].shape == (40, 306)
        assert saved.genomes[name].dtype == np.float32
        assert np.array_equal(saved.genomes[name], genomes[name])
        assert saved.fitness[name].shape == (40,)
    assert saved.round_seeds.tolist() == [123]
    assert saved.ticks_alive.shape == saved.apples_eaten.shape == saved.outcome.shape == (1, 120)
    assert not list((tmp_path / "run" / "generations").glob("*.tmp"))


# --- 4.2 the loop writes the run ---


def test_a_new_run(tmp_path):
    run, lines, summary = train_small(tmp_path, generations=2)
    names = sorted(p.relative_to(run.path).as_posix() for p in run.path.rglob("*") if p.is_file())
    assert names == [
        "best.npz",
        "config.json",
        "generations/gen_0000.npz",
        "generations/gen_0001.npz",
        "levels/1_dumb.npz",
        "levels/2_medium.npz",
        "levels/3_ok.npz",
        "levels/4_good.npz",
        "levels/5_best.npz",
        "metrics.csv",
    ]
    assert run.generations_saved == [0, 1]
    assert lines[0] == f"run directory: {run.path}"
    assert len([line for line in lines if line.startswith("gen ")]) == 6
    assert lines[-2].startswith("levels: dumb 0, ")
    assert lines[-2].endswith(", best 1")
    assert lines[-1].endswith("s per round")
    assert (summary.generations, summary.rounds, summary.interrupted) == (2, 2, False)


def test_rows_of_a_run(tmp_path):
    run, _, _ = train_small(tmp_path, generations=2)
    rows = metrics_rows(run)
    assert [(r["generation"], r["species"]) for r in rows] == [
        (str(g), s) for g in range(2) for s in ("bird", "rabbit", "mouse")
    ]
    for row in rows:
        saved = run.generation(int(row["generation"]))
        fitness = saved.fitness[row["species"]]
        assert float(row["best_fitness"]) == pytest.approx(fitness.max())
        assert float(row["mean_fitness"]) == pytest.approx(fitness.mean())
        assert float(row["median_fitness"]) == pytest.approx(np.median(fitness))
        block = slice(*{"bird": (0, 4), "rabbit": (4, 8), "mouse": (8, 12)}[row["species"]])
        assert float(row["caught"]) == np.count_nonzero(saved.outcome[0, block] == Outcome.CAUGHT)
        assert float(row["round_ticks"]) == saved.ticks_alive[0].max()


def test_a_generation_file_is_enough_to_replay_it(tmp_path):
    run, _, _ = train_small(tmp_path, generations=2)
    saved = run.generation(1)
    replay = play_round(run.config, int(saved.round_seeds[0]), saved.genomes)
    assert np.array_equal(replay.ticks_alive, saved.ticks_alive[0])
    assert np.array_equal(replay.apples_eaten, saved.apples_eaten[0])
    assert np.array_equal(replay.outcome, saved.outcome[0])


def test_best_of_the_last_generation(tmp_path):
    config = FarmConfig(
        critters=CritterConfig(per_species=4),
        round=RoundConfig(max_ticks=400),
        evolution=EvolutionConfig(elites=2, parents=4),
    )
    run, _, _ = train_small(tmp_path, generations=3, config=config)
    best, last = run.best(), run.generation(2)
    assert best.generation == 2
    for name in best.names:
        assert best.genomes[name].shape == (2, 306)
        top = np.sort(last.fitness[name])[::-1][:2]
        assert np.array_equal(best.fitness[name], top)
        for genome, fitness in zip(best.genomes[name], best.fitness[name], strict=True):
            rows = np.flatnonzero(np.all(last.genomes[name] == genome, axis=1))
            assert rows.size and last.fitness[name][rows[0]] == fitness


TWO_ELITES = FarmConfig(
    critters=CritterConfig(per_species=4),
    round=RoundConfig(max_ticks=400),
    evolution=EvolutionConfig(elites=2, parents=4),
)
"""The small farm with 2 elites. Rounds hit the 400-tick cap, so survivors tie on fitness."""


def test_ranking_gives_the_elites_of_the_next_generation(tmp_path):
    run, _, _ = train_small(tmp_path, generations=3, config=TWO_ELITES)
    one, two = run.generation(1), run.generation(2)
    order = ranking(run.config, run.seed, 1, one.fitness)
    tied = False
    for name in one.names:
        assert np.array_equal(one.genomes[name][order[name][:2]], two.genomes[name][:2])
        tied |= np.count_nonzero(one.fitness[name] == one.fitness[name].max()) > 2
    assert tied, "no species had more than 2 critters tied at the top: ties were not tested"


def test_ranking_of_the_last_generation_gives_best(tmp_path):
    run, _, _ = train_small(tmp_path, generations=3, config=TWO_ELITES)
    last, best = run.generation(2), run.best()
    order = ranking(run.config, run.seed, 2, last.fitness)
    for name in last.names:
        assert np.array_equal(last.genomes[name][order[name][:2]], best.genomes[name])


def test_loading_a_saved_generation(tmp_path):
    run, _, _ = train_small(tmp_path, generations=2, seed=3)
    first, second = run.generation(0), run.generation(1)
    expected = breed(run.config, 3, 0, first.genomes, first.fitness)
    for name in second.names:
        assert np.array_equal(second.genomes[name], expected[name])
    assert second.round_seeds.tolist() != first.round_seeds.tolist()


def run_kept_as_levels(tmp_path):
    """A run of 4 generations with the levels 0, 1, 1, 3 and 3, and no `generations/`."""
    run, _, _ = train_small(tmp_path, generations=4)
    write_levels(run, (0, 1, 1, 3, 3))
    before = {g: run.generation(g) for g in range(4)}
    shutil.rmtree(run.path / "generations")
    return run, before


def test_a_generation_kept_only_as_a_level(tmp_path):
    run, before = run_kept_as_levels(tmp_path)
    assert run.generations_saved == []
    assert run.available_generations() == [0, 1, 3]
    kept, expected = run.generation(3), before[3]
    assert kept.generation == 3 and kept.names == expected.names
    for field in ("round_seeds", "ticks_alive", "apples_eaten", "outcome"):
        assert np.array_equal(getattr(kept, field), getattr(expected, field))
    for name in kept.names:
        assert np.array_equal(kept.genomes[name], expected.genomes[name])
        assert np.array_equal(kept.fitness[name], expected.fitness[name])


def test_a_generation_kept_nowhere(tmp_path):
    run, _ = run_kept_as_levels(tmp_path)
    assert 2 not in run.available_generations()
    with pytest.raises(FileNotFoundError):
        run.generation(2)


def test_available_generations_of_a_whole_run(tmp_path):
    run, _, _ = train_small(tmp_path, generations=3)
    assert run.available_generations() == run.generations_saved == [0, 1, 2]


@pytest.mark.parametrize(
    ("generations", "text"),
    [
        (list(range(50)), "0 to 49"),
        ([0, 18, 25, 40, 49], "0, 18, 25, 40, 49"),
        ([*range(11), 18], "0 to 10, 18"),
        ([3, 4], "3, 4"),
        ([7], "7"),
        ([], "none"),
    ],
)
def test_describing_generations(generations, text):
    assert describe_generations(generations) == text


def test_same_brains_as_the_random_mode_in_a_run(tmp_path):
    run, _, _ = train_small(tmp_path, generations=1, seed=7)
    expected = random_population(SMALL, 7)
    for name, genomes in run.generation(0).genomes.items():
        assert np.array_equal(genomes, expected[name])


def test_same_seed_same_run(tmp_path):
    a, _, _ = train_small(tmp_path, generations=3, seed=4, name="a")
    b, _, _ = train_small(tmp_path, generations=3, seed=4, name="b")
    assert (a.path / "metrics.csv").read_text() == (b.path / "metrics.csv").read_text()
    for name in LEVELS:
        assert a.level_path(name).read_bytes() == b.level_path(name).read_bytes()
    for generation in range(3):
        ga, gb = a.generation(generation), b.generation(generation)
        for field in ("round_seeds", "ticks_alive", "apples_eaten", "outcome"):
            assert np.array_equal(getattr(ga, field), getattr(gb, field))
        for name in ga.names:
            assert np.array_equal(ga.genomes[name], gb.genomes[name])
            assert np.array_equal(ga.fitness[name], gb.fitness[name])


def test_different_seeds_different_runs(tmp_path):
    a, _, _ = train_small(tmp_path, generations=1, seed=4, name="a")
    b, _, _ = train_small(tmp_path, generations=1, seed=5, name="b")
    assert not np.array_equal(a.generation(0).genomes["bird"], b.generation(0).genomes["bird"])


def test_training_checks_the_population_first(tmp_path):
    too_small = FarmConfig(critters=CritterConfig(per_species=4))  # parent pool of 8
    with pytest.raises(ConfigError, match=r"evolution\.parents"):
        train(too_small, 1, 0, tmp_path / "run", "run", report=lambda line: None)
    assert not (tmp_path / "run").exists()


# --- 4.3 interrupting a run ---


class InterruptedEnvironment(FarmEnvironment):
    """Raises KeyboardInterrupt, as Ctrl+C would, while scoring generation `at`."""

    def __init__(self, config, at: int) -> None:
        super().__init__(config)
        self.calls, self.at = 0, at

    def evaluate(self, genomes, seeds):
        if self.calls == self.at:
            raise KeyboardInterrupt
        self.calls += 1
        return super().evaluate(genomes, seeds)


def test_interrupting_a_run(tmp_path):
    env = InterruptedEnvironment(SMALL, at=5)
    run, lines, summary = train_small(tmp_path, generations=100, environment=env)
    assert run.generations_saved == [0, 1, 2, 3, 4]
    assert len(metrics_rows(run)) == 15
    assert run.best().generation == 4
    assert lines[-1] == f"stopped: 5 generations finished, saved in {run.path}"
    assert summary.interrupted and summary.generations == 5


def test_levels_of_an_interrupted_run(tmp_path):
    env = InterruptedEnvironment(SMALL, at=5)
    run, lines, _ = train_small(tmp_path, generations=100, environment=env)
    assert run.level("best").generation == 4
    assert run.level("dumb").generation == 0
    assert lines[-2].startswith("levels: dumb 0, ") and lines[-2].endswith(", best 4")


def test_interrupted_before_any_generation_writes_no_levels(tmp_path):
    env = InterruptedEnvironment(SMALL, at=0)
    run, lines, _ = train_small(tmp_path, generations=100, environment=env)
    assert not (run.path / "levels").exists()
    assert not any(line.startswith("levels:") for line in lines)


def test_a_level_is_a_copy_of_its_generation(tmp_path):
    run, _, _ = train_small(tmp_path, generations=3)
    assert sorted(p.name for p in (run.path / "levels").iterdir()) == [
        "1_dumb.npz",
        "2_medium.npz",
        "3_ok.npz",
        "4_good.npz",
        "5_best.npz",
    ]
    best = run.level_path("best").read_bytes()
    assert best == (run.path / "generations" / "gen_0002.npz").read_bytes()
    assert run.level("dumb").generation == 0
