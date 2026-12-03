import numpy as np
import pytest

from farm.neuro.genetic import (
    GeneticParams,
    crossover,
    mutate,
    next_generation,
    pick_parents,
    rank,
)

N, GENES = 40, 306
NO_MUTATION = GeneticParams(mutation_rate=0.0)


def distinct_genomes(n: int = N, genes: int = GENES) -> np.ndarray:
    """Genomes whose genes are all different numbers, so each gene tells where it came from."""
    return np.arange(n * genes, dtype=np.float32).reshape(n, genes)


def random_fitness(seed: int = 0) -> np.ndarray:
    return np.random.default_rng(seed).permutation(N).astype(float) * 10


def rng(seed: int = 0) -> np.random.Generator:
    return np.random.default_rng(seed)


# --- parameters ---


def test_default_parameters():
    params = GeneticParams()
    assert (params.elites, params.parents) == (2, 8)
    assert (params.mutation_rate, params.mutation_std) == (0.1, 0.2)


@pytest.mark.parametrize(
    ("kwargs", "name"),
    [
        ({"parents": 1}, "parents"),
        ({"elites": -1}, "elites"),
        ({"mutation_rate": 1.5}, "mutation_rate"),
        ({"mutation_std": -0.1}, "mutation_std"),
    ],
)
def test_rejecting_invalid_parameters(kwargs, name):
    with pytest.raises(ValueError, match=name):
        GeneticParams(**kwargs)


def test_rejecting_a_pool_larger_than_the_population():
    with pytest.raises(ValueError, match="parent pool of 8"):
        next_generation(distinct_genomes(4), np.arange(4.0), rng(), GeneticParams())


# --- ranking ---


def test_ranking_by_fitness():
    assert rank(np.array([5.0, 9.0, 1.0, 7.0]), rng()).tolist() == [1, 3, 0, 2]


def test_ties_broken_at_random():
    equal = np.full(N, 1245.0)
    first, again, other = rank(equal, rng(0)), rank(equal, rng(0)), rank(equal, rng(1))
    assert sorted(first.tolist()) == list(range(N))
    assert np.array_equal(first, again)
    assert not np.array_equal(first, other)


def test_ties_only_reorder_equal_fitness():
    fitness = np.array([300.0, 1245.0, 1245.0, 50.0, 1245.0])
    order = rank(fitness, rng(3))
    assert sorted(order[:3].tolist()) == [1, 2, 4]
    assert order[3:].tolist() == [0, 3]


# --- elitism ---


def test_elites_are_copied_unchanged():
    genomes = np.random.default_rng(1).normal(0, 0.5, (N, GENES)).astype(np.float32)
    fitness = random_fitness()
    always = GeneticParams(mutation_rate=1.0)
    nxt = next_generation(genomes, fitness, rng(), always)
    best = np.argsort(-fitness)[:2]
    assert np.array_equal(nxt[:2], genomes[best])
    assert not np.any(np.all(nxt[2:] == genomes[best[0]], axis=1))  # children are mutated


# --- parent pool and pairing ---


def test_only_the_pool_reproduces():
    genomes, fitness = distinct_genomes(), random_fitness()
    nxt = next_generation(genomes, fitness, rng(), NO_MUTATION)
    pool = genomes[np.argsort(-fitness)[:8]]
    children = nxt[2:]
    from_pool = (children[:, None, :] == pool[None, :, :]).any(axis=1)
    assert from_pool.all()


def test_two_distinct_parents():
    pairs = pick_parents(8, 10_000, rng())
    assert pairs.shape == (10_000, 2)
    assert np.all(pairs[:, 0] != pairs[:, 1])
    assert pairs.min() == 0 and pairs.max() == 7
    for member in range(8):
        share = np.mean(np.any(pairs == member, axis=1))
        assert 0.23 <= share <= 0.27, (member, share)


# --- uniform crossover ---


def test_genes_from_two_parents_only():
    first, second = distinct_genomes(38), distinct_genomes(38) + 1_000_000
    children = crossover(first, second, rng())
    assert np.all((children == first) | (children == second))


def test_each_child_has_two_parents_in_the_pool():
    genomes, fitness = distinct_genomes(), random_fitness()
    nxt = next_generation(genomes, fitness, rng(), NO_MUTATION)
    # Every gene value is unique, so it names the genome it came from.
    source = (nxt[2:] // GENES).astype(int)
    for child in source:
        assert len(set(child.tolist())) <= 2


def test_half_from_each_parent():
    first, second = distinct_genomes(38), distinct_genomes(38) + 1_000_000
    children = crossover(first, second, rng())
    share = np.mean(children == first)
    assert 0.48 <= share <= 0.52


# --- Gaussian mutation ---


def test_mutation_rate_holds():
    genes = np.random.default_rng(2).normal(0, 0.5, (38, GENES)).astype(np.float32)
    mutated = mutate(genes, rng(), rate=0.1, std=0.2)
    share = np.mean(mutated != genes)
    assert 0.09 <= share <= 0.11


def test_mutation_size():
    genes = np.random.default_rng(2).normal(0, 0.5, (38, GENES)).astype(np.float32)
    mutated = mutate(genes, rng(), rate=1.0, std=0.2)
    noise = mutated.astype(np.float64) - genes
    assert abs(noise.mean()) <= 0.01
    assert abs(noise.std() - 0.2) <= 0.01


def test_no_mutation():
    genes = distinct_genomes(38)
    assert np.array_equal(mutate(genes, rng(), rate=0.0, std=0.2), genes)


# --- population size and seeds ---


def test_forty_in_forty_out():
    genomes = np.random.default_rng(1).normal(0, 0.5, (N, GENES)).astype(np.float32)
    nxt = next_generation(genomes, random_fitness(), rng(), GeneticParams())
    assert nxt.shape == (N, GENES)
    assert nxt.dtype == np.float32


def test_same_seed_same_children():
    genomes = np.random.default_rng(1).normal(0, 0.5, (N, GENES)).astype(np.float32)
    fitness = random_fitness()
    a = next_generation(genomes, fitness, rng(5), GeneticParams())
    b = next_generation(genomes, fitness, rng(5), GeneticParams())
    c = next_generation(genomes, fitness, rng(6), GeneticParams())
    assert np.array_equal(a, b)
    assert not np.array_equal(a, c)
