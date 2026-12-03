"""The genetic algorithm: one generation step for one species (docs/PRD.md section 6.2).

From a population of genomes and their fitness, breed the next generation:

    rank      sort by fitness, best first; equal fitness in random order
    elites    copy the top E genomes unchanged
    parents   each child gets two distinct parents from the top K
    crossover each gene comes from either parent, with probability 0.5
    mutation  each child gene, with probability p, gets Gaussian noise N(0, sigma)

Genomes are rows of a 2-D array. Like `brain.py`, this module knows nothing about the farm:
it imports numpy only, so another environment could reuse it.
"""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class GeneticParams:
    elites: int = 2
    """Top genomes copied unchanged into the next generation."""
    parents: int = 8
    """Size of the parent pool: the top genomes that may reproduce."""
    mutation_rate: float = 0.1
    """Probability that a child gene is mutated."""
    mutation_std: float = 0.2
    """Standard deviation of the Gaussian noise added to a mutated gene."""

    def __post_init__(self) -> None:
        if self.elites < 0:
            raise ValueError(f"elites: must not be negative, got {self.elites}")
        if self.parents < 2:
            raise ValueError(f"parents: needs at least 2 to pair, got {self.parents}")
        if not 0.0 <= self.mutation_rate <= 1.0:
            raise ValueError(f"mutation_rate: must be between 0 and 1, got {self.mutation_rate}")
        if self.mutation_std < 0:
            raise ValueError(f"mutation_std: must not be negative, got {self.mutation_std}")


def rank(fitness: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Indices of the genomes from the highest fitness to the lowest.

    Genomes with equal fitness come in a random order drawn from `rng`.
    """
    fitness = np.asarray(fitness, dtype=np.float64)
    tie_break = rng.random(len(fitness))
    return np.lexsort((tie_break, -fitness))


def pick_parents(pool: int, count: int, rng: np.random.Generator) -> np.ndarray:
    """`count` pairs of distinct parents, uniformly from `pool` candidates. Shape (count, 2)."""
    first = rng.integers(pool, size=count)
    second = rng.integers(pool - 1, size=count)
    second += second >= first  # skip the first parent: every distinct pair is equally likely
    return np.stack([first, second], axis=1)


def crossover(first: np.ndarray, second: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Uniform crossover: each gene comes from `first` or `second` with probability 0.5."""
    from_first = rng.random(first.shape) < 0.5
    return np.where(from_first, first, second)


def mutate(genes: np.ndarray, rng: np.random.Generator, rate: float, std: float) -> np.ndarray:
    """Add N(0, std) noise to each gene with probability `rate`. Returns a new array."""
    mutated = rng.random(genes.shape) < rate
    noise = rng.normal(0.0, std, size=genes.shape)
    return (genes + np.where(mutated, noise, 0.0)).astype(genes.dtype)


def next_generation(
    genomes: np.ndarray, fitness: np.ndarray, rng: np.random.Generator, params: GeneticParams
) -> np.ndarray:
    """Breed the next generation: the elites first, then the children. Same shape and type."""
    n = len(genomes)
    if params.elites > n or params.parents > n:
        raise ValueError(
            f"a population of {n} cannot have {params.elites} elites and a parent pool of "
            f"{params.parents}"
        )
    order = rank(fitness, rng)
    elites = genomes[order[: params.elites]]
    pool = genomes[order[: params.parents]]

    pairs = pick_parents(params.parents, n - params.elites, rng)
    children = crossover(pool[pairs[:, 0]], pool[pairs[:, 1]], rng)
    children = mutate(children, rng, params.mutation_rate, params.mutation_std)
    return np.concatenate([elites, children]).astype(genomes.dtype)
