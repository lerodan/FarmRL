from dataclasses import astuple

import numpy as np
import pytest

from farm import evaluation as ev
from farm import replay
from farm.config import FarmConfig, FoxConfig
from farm.evolution import round_seeds
from farm.runs import load_run
from farm.sim.round import Outcome, play_round
from tests.test_replay import TEN, assert_reproduces, play, trained, without_generation_files

# --- 2.1 evaluation seeds ---


def test_same_rounds_for_every_run(tmp_path):
    for seed in (0, 5):
        run = trained(tmp_path / f"run{seed}", generations=1, seed=seed)
        genomes = run.generation(0).genomes
        results = [play_round(run.config, s, genomes) for s in ev.eval_seeds(2)]
        for row in ev.evaluate_run(run, [0], seeds=2):
            block = results[0].of_species(row.species)
            life = np.mean([r.ticks_alive[block].mean() for r in results])
            assert row.mean_life_ticks == pytest.approx(life)
    assert len(set(ev.eval_seeds(10))) == 10


def test_more_seeds_extend_the_list():
    assert ev.eval_seeds(5)[:3] == ev.eval_seeds(3)


def test_not_a_training_round():
    training = {s for g in range(300) for s in round_seeds(0, g, 1)}
    assert not training & set(ev.eval_seeds(10))


# --- 2.2 what an evaluation plays ---


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    return trained(tmp_path_factory.mktemp("runs") / "ten")


def test_metrics_from_the_rounds_played(run):
    rows = ev.evaluate_run(run, [1], seeds=2)
    genomes = run.generation(1).genomes
    results = [play_round(run.config, s, genomes) for s in ev.eval_seeds(2)]
    tps = run.config.world.ticks_per_second
    assert [row.species for row in rows] == list(run.config.critters.names)
    for row in rows:
        block = results[0].of_species(row.species)
        life = [r.ticks_alive[block].mean() for r in results]
        assert row.generation == 1 and row.seeds == 2
        assert row.mean_life_ticks == pytest.approx(np.mean(life))
        assert row.life_std_ticks == pytest.approx(np.std(life))
        assert row.mean_apples == pytest.approx(
            np.mean([r.apples_eaten[block].mean() for r in results])
        )
        for field, outcome in (
            ("caught", Outcome.CAUGHT),
            ("starved", Outcome.STARVED),
            ("alive", Outcome.SURVIVED),
        ):
            counts = [np.count_nonzero(r.outcome[block] == outcome) for r in results]
            assert getattr(row, field) == pytest.approx(np.mean(counts))
        assert row.round_ticks == pytest.approx(np.mean([r.end_tick for r in results]))
        assert row.caught + row.starved + row.alive == run.config.critters.per_species
        assert row.mean_life_ticks / tps > 0


def test_same_round_as_a_replay(run):
    rows = ev.evaluate_generation(run, 2, seeds=1)
    watched = play(replay.generation(run, 2, seed=ev.eval_seed(0)))
    for row in rows:
        block = watched.of_species(row.species)
        assert row.mean_life_ticks == pytest.approx(watched.ticks_alive[block].mean())
    saved = play_round(run.config, ev.eval_seed(0), run.generation(2).genomes)
    assert np.array_equal(watched.ticks_alive, saved.ticks_alive)
    assert np.array_equal(watched.outcome, saved.outcome)


def test_a_run_trained_with_other_parameters(tmp_path):
    config = FarmConfig(
        critters=TEN.critters, round=TEN.round, evolution=TEN.evolution, foxes=FoxConfig(count=3)
    )
    other = trained(tmp_path / "three", config, generations=1)
    rows = ev.evaluate_generation(other, 0, seeds=1)
    with_three = play_round(config, ev.eval_seed(0), other.generation(0).genomes)
    for row in rows:
        block = with_three.of_species(row.species)
        assert row.mean_life_ticks == pytest.approx(with_three.ticks_alive[block].mean())
    assert replay.generation(other, 0).new_world().config.foxes.count == 3


def test_a_generation_read_from_a_level(run, tmp_path):
    kept = without_generation_files(run, tmp_path)
    assert ev.evaluate_run(kept, [0, 2], seeds=1) == ev.evaluate_run(run, [0, 2], seeds=1)


def test_last_and_order(run):
    assert ev.resolve_generations(run, [2, 0, "last"]) == [2, 0, 2]


def test_generation_not_available(run, tmp_path):
    with pytest.raises(ev.EvaluationError, match=r"generation 80 .*available: 0 to 2\)"):
        ev.resolve_generations(run, [0, 80])
    kept = without_generation_files(run, tmp_path)
    with pytest.raises(ev.EvaluationError, match=r"generations 7, 9 "):
        ev.resolve_generations(load_run(kept.path), [0, 7, 9])


# --- 2.3 improvement, criterion and file ---


def row(generation, species, life_s, tps=30):
    return ev.SpeciesEvaluation(generation, species, 10, life_s * tps, 0.0, 0.0, 0, 0, 0, 0)


def test_a_species_that_meets_the_criterion():
    found = ev.improvements([row(0, "bird", 12.0), row(299, "bird", 39.0)])
    assert len(found) == 1 and found[0].ratio == pytest.approx(3.25) and found[0].met
    lines = ev.improvement_lines(found)
    assert lines[0].startswith("improvement, gen 0 to 299")
    assert lines[1] == "  bird  ×3.25  met"
    assert lines[-1] == "criterion S1: met for every species"


def test_a_species_that_misses_it():
    rows = [row(0, name, 10.0) for name in ("bird", "rabbit", "mouse")]
    rows += [row(50, "bird", 21.0), row(50, "rabbit", 30.0), row(50, "mouse", 45.0)]
    found = ev.improvements(rows)
    assert [(i.species, i.met) for i in found] == [
        ("bird", False),
        ("rabbit", True),
        ("mouse", True),
    ]
    lines = ev.improvement_lines(found)
    assert "bird    ×2.10  not met" in lines[1]
    assert lines[-1] == "criterion S1: not met for bird"


def test_one_generation():
    assert ev.improvements([row(5, "bird", 10.0), row(5, "rabbit", 9.0)]) == []
    assert ev.improvement_lines([]) == []


def test_first_and_last_in_the_order_given():
    found = ev.improvements([row(49, "bird", 30.0), row(0, "bird", 10.0)])
    assert (found[0].first, found[0].last, found[0].ratio) == (49, 0, pytest.approx(1 / 3))


def test_writing_the_evaluation(run, tmp_path):
    rows = ev.evaluate_run(run, [0, 2], seeds=2)
    ev.write_csv(tmp_path / "eval.csv", rows)
    lines = (tmp_path / "eval.csv").read_text().splitlines()
    assert lines[0] == ",".join(ev.CSV_HEADER)
    assert len(lines) == 7
    read = ev.read_csv(tmp_path / "eval.csv")
    assert len(read) == len(rows)
    for got, expected in zip(read, rows, strict=True):
        assert astuple(got)[:3] == astuple(expected)[:3]
        assert astuple(got)[3:] == pytest.approx(astuple(expected)[3:], rel=1e-9)


def test_same_evaluation_twice(run, tmp_path):
    for name in ("a.csv", "b.csv"):
        ev.write_csv(tmp_path / name, ev.evaluate_run(run, [0, 2], seeds=2))
    assert (tmp_path / "a.csv").read_bytes() == (tmp_path / "b.csv").read_bytes()


def test_printed_rows(run):
    rows = ev.evaluate_run(run, [0], seeds=2)
    header = ev.header_lines(run, 2)
    assert header[0] == f"eval: {run.path}, 2 seeds"
    tps = run.config.world.ticks_per_second
    line = ev.row_line(rows[0], tps)
    assert line.split()[:2] == ["0", "bird"]
    assert f"{rows[0].mean_life_ticks / tps:.1f} ± " in line


def test_level_replay_matches_saved(run):
    # A level read through `Run.generation` still replays to its saved results.
    assert_reproduces(play(replay.level(run, "best")), run.level("best"))
