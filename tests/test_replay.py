import shutil

import numpy as np
import pytest

from farm import replay
from farm.config import CritterConfig, EvolutionConfig, FarmConfig, FoxConfig, RoundConfig
from farm.evolution import train
from farm.levels import write_levels
from farm.runs import LEVELS, load_run
from farm.sim.critters import DeathCause
from farm.sim.round import round_result

TEN = FarmConfig(
    critters=CritterConfig(per_species=10),
    round=RoundConfig(max_ticks=400),
    evolution=EvolutionConfig(elites=2, parents=4),
)
"""A small farm for replays: 10 critters per species, so the best mix takes 2 per level."""

DEFAULT_SHORT = FarmConfig(round=RoundConfig(max_ticks=300))
"""40 critters per species, as by default, with short rounds."""


def trained(path, config=TEN, generations=3, seed=0):
    train(config, generations, seed, path, "test", report=lambda line: None)
    return load_run(path)


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    return trained(tmp_path_factory.mktemp("runs") / "ten")


@pytest.fixture(scope="module")
def default_run(tmp_path_factory):
    return trained(tmp_path_factory.mktemp("runs") / "default", DEFAULT_SHORT, generations=2)


def play(r: replay.Replay):
    world = r.new_world()
    while not world.round_over:
        world.step()
    return round_result(world)


def assert_reproduces(result, saved) -> None:
    assert np.array_equal(result.ticks_alive, saved.ticks_alive[0])
    assert np.array_equal(result.apples_eaten, saved.apples_eaten[0])
    assert np.array_equal(result.outcome, saved.outcome[0])


# --- 4.1 generations and levels ---


def test_run_trained_with_other_parameters(tmp_path):
    config = FarmConfig(
        critters=CritterConfig(per_species=4),
        foxes=FoxConfig(count=3),
        round=RoundConfig(max_ticks=100),
        evolution=EvolutionConfig(elites=1, parents=4),
    )
    r = replay.generation(trained(tmp_path / "run", config, generations=1), 0)
    assert FarmConfig().foxes.count == 4
    assert r.config == config
    assert r.new_world().config.foxes.count == 3


def test_same_deaths_at_the_same_ticks(run):
    r = replay.generation(run, 1)
    saved = run.generation(1)
    assert r.seed == int(saved.round_seeds[0])
    assert r.label == "gen 1"
    assert_reproduces(play(r), saved)


def test_a_run_saved_before_the_gate(tmp_path):
    """A run trained with the corners, saved before `foxes.entry` existed, still loads with the
    corners and replays as it was trained."""
    import json
    from dataclasses import replace

    config = replace(TEN, foxes=replace(TEN.foxes, entry="corners"))
    path = tmp_path / "old"
    trained(path, config, generations=2)
    saved = json.loads((path / "config.json").read_text())
    del saved["config"]["foxes"]["entry"], saved["config"]["foxes"]["entry_gap_s"]
    (path / "config.json").write_text(json.dumps(saved))

    old = load_run(path)
    assert old.config == config
    r = replay.generation(old, 1)
    assert r.new_world().foxes.count == 4  # in the corners from tick 0
    assert_reproduces(play(r), old.generation(1))


def test_the_last_generation(run):
    r = replay.generation(run, "last")
    assert r.label == "gen 2"
    for name in run.config.critters.names:
        assert np.array_equal(r.genomes[name], run.generation(2).genomes[name])


def test_a_level_reproduces_its_generation(run, tmp_path):
    copy = tmp_path / "copy"
    shutil.copytree(run.path, copy)
    shutil.rmtree(copy / "generations")
    kept = load_run(copy)
    r = replay.level(kept, "best")
    assert r.label == "gen 2 (best)"
    assert_reproduces(play(r), kept.level("best"))


def test_another_round_for_the_same_brains(run):
    saved = replay.generation(run, 1)
    other = replay.generation(run, 1, seed=12345)
    assert other.seed == 12345
    for name in run.config.critters.names:
        assert np.array_equal(saved.genomes[name], other.genomes[name])
    assert not np.array_equal(play(saved).ticks_alive, play(other).ticks_alive)


def test_elites_play_again_in_the_next_generation(run):
    r = replay.generation(run, 1)
    nxt = run.generation(2)
    per = run.config.critters.per_species
    for k, name in enumerate(run.config.critters.names):
        block = slice(k * per, (k + 1) * per)
        elite_rows = np.flatnonzero(r.elite[block])
        in_rank_order = elite_rows[np.argsort(r.rank[block][elite_rows])]
        assert np.array_equal(r.genomes[name][in_rank_order], nxt.genomes[name][:2])


def test_elites_of_the_last_generation(run):
    r = replay.generation(run, "last")
    best = run.best()
    per = run.config.critters.per_species
    for k, name in enumerate(run.config.critters.names):
        block = slice(k * per, (k + 1) * per)
        rows = np.flatnonzero(r.elite[block])
        rows = rows[np.argsort(r.rank[block][rows])]
        assert np.array_equal(r.genomes[name][rows], best.genomes[name])


def test_top_elite_first(run):
    r = replay.generation(run, 0)
    per = run.config.critters.per_species
    for k, name in enumerate(run.config.critters.names):
        block = slice(k * per, (k + 1) * per)
        assert sorted(r.rank[block]) == list(range(per))
        top = int(np.flatnonzero(r.rank[block] == 0)[0])
        assert r.elite[block][top]
        assert np.array_equal(r.genomes[name][top], run.generation(1).genomes[name][0])


def test_random_brains_have_no_elites_and_genome_order():
    r = replay.random_brains(TEN, 3)
    assert not r.elite.any()
    assert r.rank.tolist() == list(range(10)) * 3
    assert r.label is None


def test_not_a_run_directory(tmp_path):
    with pytest.raises(replay.ReplayError, match="not a run directory") as error:
        replay.open_run(tmp_path)
    assert str(tmp_path) in str(error.value)


def test_generation_not_saved(run):
    with pytest.raises(replay.ReplayError, match=r"generation 80 .*available: 0 to 2\)"):
        replay.generation(run, 80)


def without_generation_files(run, tmp_path, levels=None):
    """A copy of `run` whose `generations/` folder is deleted, after writing `levels` if given."""
    copy = tmp_path / "copy"
    shutil.copytree(run.path, copy)
    if levels is not None:
        write_levels(load_run(copy), levels)
    shutil.rmtree(copy / "generations")
    return load_run(copy)


def test_a_run_without_its_generation_files(run, tmp_path):
    before = replay.generation(run, "last")
    kept = without_generation_files(run, tmp_path)
    after = replay.generation(kept, "last")
    assert after.label == "gen 2" and after.seed == before.seed
    for name in run.config.critters.names:
        assert np.array_equal(after.genomes[name], before.genomes[name])
    assert np.array_equal(after.elite, before.elite)
    assert np.array_equal(after.rank, before.rank)
    assert_reproduces(play(after), run.generation(2))


def test_generation_not_kept(run, tmp_path):
    kept = without_generation_files(run, tmp_path, levels=(0, 0, 2, 2, 2))
    assert replay.generation(kept, 0).label == "gen 0"
    with pytest.raises(replay.ReplayError, match=r"generation 1 .*available: 0, 2\)"):
        replay.generation(kept, 1)


def test_levels_not_written(run, tmp_path):
    copy = tmp_path / "copy"
    shutil.copytree(run.path, copy)
    shutil.rmtree(copy / "levels")
    kept = load_run(copy)
    for build in (lambda: replay.best_mix(kept), lambda: replay.level(kept, "ok")):
        with pytest.raises(replay.ReplayError, match=r"farm levels --run"):
            build()


# --- 4.2 the best mix ---


def test_eight_from_each_level(default_run):
    r = replay.best_mix(default_run)
    best = default_run.best()
    names = default_run.config.critters.names
    assert [len(r.genomes[name]) for name in names] == [40, 40, 40]
    for name in names:
        genomes = r.genomes[name]
        for slot, level in enumerate(("best", "good", "ok", "medium", "dumb")):
            pool = default_run.level(level).genomes[name]
            for genome in genomes[8 * slot : 8 * (slot + 1)]:
                assert np.any(np.all(pool == genome, axis=1)), f"{name} {level}"
        assert np.array_equal(genomes[:2], best.genomes[name])
        assert len(np.unique(genomes[:8], axis=0)) == 8


def test_same_mix_every_time(default_run):
    a, b = replay.best_mix(default_run), replay.best_mix(default_run)
    for name in default_run.config.critters.names:
        assert np.array_equal(a.genomes[name], b.genomes[name])
    assert np.array_equal(a.elite, b.elite)


def test_only_the_best_elites_are_elites(default_run):
    r = replay.best_mix(default_run)
    assert r.label == "best mix"
    assert np.count_nonzero(r.elite) == 6
    for k in range(3):
        block = slice(40 * k, 40 * (k + 1))
        assert r.elite[block][:2].all() and not r.elite[block][2:].any()
        assert r.rank[block].tolist() == list(range(40))


def test_the_small_mix_takes_two_per_level(run):
    r = replay.best_mix(run)
    best = run.best()
    for name in run.config.critters.names:
        assert len(r.genomes[name]) == 10
        assert np.array_equal(r.genomes[name][:2], best.genomes[name])
    assert np.count_nonzero(r.elite) == 6


def test_the_mix_plays_with_the_best_seed(run):
    r = replay.best_mix(run)
    assert r.seed == int(run.level("best").round_seeds[0])
    assert replay.best_mix(run, seed=9).seed == 9
    assert play(r).end_tick > 0


# --- 4.3 the highlighted critter ---


def test_highlight_starts_on_the_top_elite(run):
    r = replay.generation(run, 1)
    world = r.new_world()
    for species in range(3):
        row = replay.highlight_row(world, r, species)
        assert world.critters.species[row] == species
        assert r.rank[row] == 0 and r.elite[row]


def test_the_highlight_passes_on(run):
    r = replay.generation(run, 1)
    world = r.new_world()
    top = replay.highlight_row(world, r, 1)
    world.critters.kill([top], 1, DeathCause.CAUGHT)
    row = replay.highlight_row(world, r, 1)
    assert row != top and r.rank[row] == 1


def test_random_brains_highlight_in_genome_order():
    r = replay.random_brains(TEN, 0)
    world = r.new_world()
    assert replay.highlight_row(world, r, 2) == 20
    world.critters.kill([20, 21], 1, DeathCause.STARVED)
    assert replay.highlight_row(world, r, 2) == 22


def test_no_highlight(run):
    r = replay.generation(run, 1)
    world = r.new_world()
    assert replay.highlight_row(world, r, None) is None
    world.critters.kill(np.arange(10, 20), 1, DeathCause.CAUGHT)
    assert replay.highlight_row(world, r, 1) is None
    empty = replay.empty(TEN, 0)
    assert replay.highlight_row(empty.new_world(), empty, 0) is None


def test_every_level_can_be_replayed(run):
    for name in LEVELS:
        r = replay.level(run, name)
        assert r.label == f"gen {run.level(name).generation} ({name})"


# --- until all dead ---


def test_until_all_dead_plays_the_same_round_further(run):
    original = replay.generation(run, "last")
    longer = replay.until_all_dead(original)
    a, b = original.new_world(), longer.new_world()
    while not a.round_over:
        a.step()
        b.step()
        assert np.array_equal(a.critters.pos, b.critters.pos)
        assert np.array_equal(a.critters.alive, b.critters.alive)
        assert np.array_equal(a.foxes.pos, b.foxes.pos)
    assert b.round_over == (not b.critters.alive.any())
    while not b.round_over:
        b.step()
    assert not b.critters.alive.any()
    assert b.end_tick >= a.end_tick


def test_until_all_dead_keeps_the_rest_of_the_replay(run):
    original = replay.best_mix(run)
    longer = replay.until_all_dead(original)
    assert longer.config.round == RoundConfig(max_ticks=replay.NO_TICK_CAP, end_alive=0)
    assert longer.config.foxes == original.config.foxes
    assert longer.config.critters == original.config.critters
    assert (longer.seed, longer.label) == (original.seed, original.label)
    assert longer.genomes is original.genomes
    assert np.array_equal(longer.elite, original.elite)
    assert np.array_equal(longer.rank, original.rank)
    assert longer.caption == original.caption + " — until all dead"
