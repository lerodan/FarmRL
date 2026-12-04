"""A brain for many individuals at once: one hidden layer, fixed topology, tanh everywhere.

Each individual's weights are a flat genome of 32-bit genes, in this order:

    w1  input -> hidden weights, grouped by input   (inputs * hidden)
    b1  hidden biases                               (hidden)
    w2  hidden -> output weights, grouped by hidden (hidden * outputs)
    b2  output biases                               (outputs)

Weights of all individuals are stacked along a first axis `n`, so one call evaluates every
brain:

    hidden  = tanh(inputs . w1 + b1)
    outputs = tanh(hidden . w2 + b2)

`forward` returns the outputs; `layers` returns the hidden activations too, for the viewer.
"""

from dataclasses import dataclass
from typing import NamedTuple

import numpy as np

GENE_DTYPE = np.float32


@dataclass(frozen=True)
class Architecture:
    """Layer sizes. The topology never changes; only the weights evolve."""

    inputs: int
    hidden: int
    outputs: int

    def __post_init__(self) -> None:
        for name in ("inputs", "hidden", "outputs"):
            value = getattr(self, name)
            if value <= 0:
                raise ValueError(f"{name}: must be positive, got {value}")

    @property
    def genome_size(self) -> int:
        i, h, o = self.inputs, self.hidden, self.outputs
        return i * h + h + h * o + o


class Weights(NamedTuple):
    """Stacked weights of `n` brains."""

    w1: np.ndarray
    """Input -> hidden, shape (n, inputs, hidden)."""
    b1: np.ndarray
    """Hidden biases, shape (n, hidden)."""
    w2: np.ndarray
    """Hidden -> output, shape (n, hidden, outputs)."""
    b2: np.ndarray
    """Output biases, shape (n, outputs)."""


def unflatten(arch: Architecture, genomes: np.ndarray) -> Weights:
    """Weights of each genome in `genomes`, shape (n, genome_size).

    The weights are views into `genomes`, not copies.
    """
    genomes = np.asarray(genomes)
    if genomes.ndim != 2 or genomes.shape[1] != arch.genome_size:
        raise ValueError(f"genomes: expected shape (n, {arch.genome_size}), got {genomes.shape}")
    n = genomes.shape[0]
    i, h, o = arch.inputs, arch.hidden, arch.outputs
    w1, b1, w2, b2 = np.split(genomes, np.cumsum([i * h, h, h * o]), axis=1)
    return Weights(w1.reshape(n, i, h), b1, w2.reshape(n, h, o), b2)


def flatten(weights: Weights) -> np.ndarray:
    """Genomes of the stacked `weights`, shape (n, genome_size). The inverse of `unflatten`."""
    n = weights.w1.shape[0]
    w1, b1, w2, b2 = weights
    return np.concatenate([w1.reshape(n, -1), b1, w2.reshape(n, -1), b2], axis=1)


def layers(weights: Weights, inputs: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Hidden activations, shape (n, hidden), and outputs, shape (n, outputs), of all `n`
    brains, each between -1 and 1.

    `inputs` has shape (n, inputs): row k is what brain k senses.
    """
    w1, b1, w2, b2 = weights
    inputs = np.asarray(inputs, dtype=w1.dtype)
    hidden = np.tanh(np.einsum("ni,nih->nh", inputs, w1) + b1)
    return hidden, np.tanh(np.einsum("nh,nho->no", hidden, w2) + b2)


def forward(weights: Weights, inputs: np.ndarray) -> np.ndarray:
    """Outputs of all `n` brains, shape (n, outputs), each between -1 and 1.

    `inputs` has shape (n, inputs): row k is what brain k senses.
    """
    return layers(weights, inputs)[1]


def random_genomes(
    arch: Architecture, count: int, rng: np.random.Generator, std: float = 0.5
) -> np.ndarray:
    """`count` generation-0 genomes: every gene drawn independently from N(0, std)."""
    return rng.normal(0.0, std, size=(count, arch.genome_size)).astype(GENE_DTYPE)
