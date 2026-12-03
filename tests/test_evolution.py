import numpy as np
import pytest

from farm.config import CritterConfig, EvolutionConfig, FarmConfig, RoundConfig
from farm.evolution import (
    Evaluation,
    FarmEnvironment,
    breed,
    first_generation,
    round_seed,
    round_seeds,
    species_metrics,
)
from farm.sim.critters import random_population
from farm.sim.round import Outcome, RoundResult, play_round
from farm.sim.world import EndReason

SMALL = FarmConfig(
    critters=CritterConfig(per_species=4),
    round=RoundConfig(max_ticks=400),
    evolution=EvolutionConfig(elites=1, parents=4),
)
"""A fast farm for the loop: 4 critters per species and rounds of at most 400 ticks."""


# --- 3.1 the environment and round seeds ---


def test_scoring_one_generation():
    config = FarmConfig()
    genomes = random_population(config, 0)
    seed = round_seed(0, 0, 0)
    evaluation = FarmEnvironment(config).evaluate(genomes, [seed])

    assert evaluation.fitness.shape == (120,)
    assert len(evaluation.rounds) == 1
    expected = play_round(config, seed, genomes).ticks_alive
    assert np.array_equal(evaluation.fitness, expected)  # one round: fitness = ticks alive
    assert evaluation.names == ("bird", "rabbit", "mouse")
    assert evaluation.of_species("rabbit") == slice(40, 80)


def test_two_rounds_per_generation():
    genomes = random_population(SMALL, 3)
    seeds = round_seeds(3, generation=0, rounds=2)
    evaluation = FarmEnvironment(SMALL).evaluate(genomes, seeds)

    first, second = (play_round(SMALL, seed, genomes).ticks_alive for seed in seeds)
    assert not np.array_equal(first, second), "the two rounds should differ"
    assert np.array_equal(evaluation.fitness, (first + second) / 2)


def test_evaluation_needs_a_round():
    with pytest.raises(ValueError, match="at least one round"):
        FarmEnvironment(SMALL).evaluate(random_population(SMALL, 0), [])


def test_seeds_of_a_run():
    seeds = [round_seed(0, g, r) for g in range(3) for r in range(2)]
    again = [round_seed(0, g, r) for g in range(3) for r in range(2)]
    other = [round_seed(1, g, r) for g in range(3) for r in range(2)]
    assert len(set(seeds)) == 6
    assert seeds == again
    assert not set(seeds) & set(other)
    assert round_seeds(0, 2, 2) == seeds[4:]
    assert all(isinstance(seed, int) and 0 <= seed < 2**32 for seed in seeds)


# --- 3.2 breeding per species and metrics ---


def test_same_brains_as_the_random_mode():
    genomes = first_generation(FarmConfig(), 7)
    expected = random_population(FarmConfig(), 7)
    for name in ("bird", "rabbit", "mouse"):
        assert np.array_equal(genomes[name], expected[name])


def signed_population(config: FarmConfig) -> dict[str, np.ndarray]:
    """Bird genes all positive, rabbit and mouse genes all negative."""
    genomes = random_population(config, 0)
    return {name: (np.abs(g) + 0.01) * (1 if name == "bird" else -1) for name, g in genomes.items()}


def random_fitness(config: FarmConfig, seed: int = 0) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(seed)
    n = config.critters.per_species
    return {name: rng.permutation(n).astype(float) for name in config.critters.names}


def test_no_interbreeding():
    config = FarmConfig(evolution=EvolutionConfig(mutation_rate=0.0))
    nxt = breed(config, 0, 0, signed_population(config), random_fitness(config))
    assert np.all(nxt["bird"] > 0)
    assert np.all(nxt["rabbit"] < 0)
    assert np.all(nxt["mouse"] < 0)


def test_elites_play_again():
    config = FarmConfig()
    genomes, fitness = random_population(config, 0), random_fitness(config)
    nxt = breed(config, 0, 0, genomes, fitness)
    for name in config.critters.names:
        best = np.argsort(-fitness[name])[:2]
        assert np.array_equal(nxt[name][:2], genomes[name][best])
        assert nxt[name].shape == (40, 306)


def test_breeding_seeds_differ_by_generation_and_species():
    config = FarmConfig()
    genomes, fitness = random_population(config, 0), random_fitness(config)
    a, again = breed(config, 0, 0, genomes, fitness), breed(config, 0, 0, genomes, fitness)
    later, other_run = breed(config, 0, 1, genomes, fitness), breed(config, 1, 0, genomes, fitness)
    assert np.array_equal(a["bird"], again["bird"])
    assert not np.array_equal(a["bird"][2:], later["bird"][2:])
    assert not np.array_equal(a["bird"][2:], other_run["bird"][2:])


def hand_made_round(end_tick, ticks, apples, outcome) -> RoundResult:
    return RoundResult(
        end_tick=end_tick,
        end_reason=EndReason.FEW_LEFT,
        names=("a", "b"),
        species=np.array([0, 0, 0, 1, 1, 1], dtype=np.int8),
        ticks_alive=np.array(ticks),
        apples_eaten=np.array(apples),
        outcome=np.array(outcome, dtype=np.int8),
    )


def test_metrics_over_two_rounds():
    S, C, A = Outcome.STARVED, Outcome.CAUGHT, Outcome.SURVIVED
    first = hand_made_round(100, [100, 40, 20, 100, 70, 10], [2, 0, 1, 3, 0, 0], [A, C, S, A, S, C])
    second = hand_made_round(
        300, [300, 60, 300, 90, 300, 300], [4, 2, 0, 1, 1, 1], [A, C, A, S, A, A]
    )
    fitness = np.mean([first.ticks_alive, second.ticks_alive], axis=0)
    evaluation = Evaluation(("a", "b"), first.species, fitness, (first, second))

    a, b = species_metrics(7, evaluation)
    assert (a.generation, a.species) == (7, "a")
    assert a.best_fitness == 200.0  # fitness of a: 200, 50, 160
    assert a.mean_fitness == pytest.approx(410 / 3)
    assert a.median_fitness == 160.0
    assert a.mean_apples == pytest.approx((1.0 + 2.0) / 2)
    assert (a.caught, a.starved) == (1.0, 0.5)  # caught 1 and 1; starved 1 and 0
    assert a.round_ticks == 200.0
    assert (b.caught, b.starved) == (0.5, 1.0)  # caught 1 and 0; starved 1 and 1
    assert b.best_fitness == 185.0  # fitness of b: 95, 185, 155


def test_stats_line():
    row = species_metrics(0, FarmEnvironment(SMALL).evaluate(random_population(SMALL, 0), [1]))[0]
    line = row.stats_line()
    for word in ("gen", "bird", "best", "mean", "median", "apples", "caught", "starved", "ticks"):
        assert word in line
    assert line.startswith("gen    0  bird")
