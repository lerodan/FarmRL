import subprocess
import sys

import numpy as np
import pytest

from farm.neuro.brain import (
    Architecture,
    flatten,
    forward,
    layers,
    random_genomes,
    unflatten,
)

CRITTER = Architecture(inputs=16, hidden=16, outputs=2)


def one_genome(**genes: float) -> np.ndarray:
    """A single default critter genome, zero except for the genes given by position."""
    genome = np.zeros((1, CRITTER.genome_size), dtype=np.float32)
    for position, value in genes.items():
        genome[0, int(position.removeprefix("g"))] = value
    return genome


# --- 2.1 architecture and genome layout ---


def test_default_genome_size():
    assert CRITTER.genome_size == 306
    assert 16 * 16 + 16 + 16 * 2 + 2 == 306


def test_smaller_hidden_layer():
    assert Architecture(16, 8, 2).genome_size == 154


def test_sizes_must_be_positive():
    with pytest.raises(ValueError, match="hidden"):
        Architecture(16, 0, 2)


def test_first_gene_is_input_1_to_hidden_1():
    w = unflatten(CRITTER, one_genome(g0=1.0))
    assert w.w1[0, 0, 0] == 1
    assert np.count_nonzero(w.w1) == 1
    assert not w.b1.any() and not w.w2.any() and not w.b2.any()


def test_genes_are_grouped_by_input():
    # Gene 17 is the second weight leaving input 2: input 2 -> hidden 2.
    w = unflatten(CRITTER, one_genome(g17=1.0))
    assert w.w1[0, 1, 1] == 1


def test_gene_304_is_the_first_output_bias():
    w = unflatten(CRITTER, one_genome(g304=1.0))
    assert w.b2[0, 0] == 1
    assert not w.w1.any() and not w.b1.any() and not w.w2.any()
    assert np.count_nonzero(w.b2) == 1


def test_weight_shapes():
    genomes = np.zeros((120, 306), dtype=np.float32)
    w = unflatten(CRITTER, genomes)
    assert w.w1.shape == (120, 16, 16)
    assert w.b1.shape == (120, 16)
    assert w.w2.shape == (120, 16, 2)
    assert w.b2.shape == (120, 2)


def test_weights_are_views_of_the_genomes():
    genomes = np.zeros((3, 306), dtype=np.float32)
    w = unflatten(CRITTER, genomes)
    genomes[2, 305] = 7.0
    assert w.b2[2, 1] == 7.0


def test_wrong_genome_size_is_rejected():
    with pytest.raises(ValueError, match="306"):
        unflatten(CRITTER, np.zeros((4, 305), dtype=np.float32))


def test_round_trip():
    genomes = random_genomes(CRITTER, 120, np.random.default_rng(0))
    back = flatten(unflatten(CRITTER, genomes))
    assert back.dtype == np.float32
    assert np.array_equal(back, genomes)


# --- 2.2 forward pass ---


def test_all_zero_genome():
    inputs = np.random.default_rng(1).uniform(-1, 1, size=(1, 16))
    out = forward(unflatten(CRITTER, one_genome()), inputs)
    assert np.array_equal(out, [[0.0, 0.0]])


def test_output_biases_only():
    inputs = np.random.default_rng(2).uniform(-1, 1, size=(1, 16))
    out = forward(unflatten(CRITTER, one_genome(g304=0.5, g305=-0.5)), inputs)
    assert out[0] == pytest.approx([np.tanh(0.5), np.tanh(-0.5)], abs=1e-6)


def test_one_path_through_the_network():
    # Input 1 -> hidden 1 is gene 0; hidden 1 -> output 1 is gene 272.
    inputs = np.zeros((1, 16))
    inputs[0, 0] = 0.5
    out = forward(unflatten(CRITTER, one_genome(g0=2.0, g272=3.0)), inputs)
    assert out[0] == pytest.approx([np.tanh(3 * np.tanh(1.0)), 0.0], abs=1e-6)


def test_outputs_stay_between_minus_one_and_one():
    rng = np.random.default_rng(3)
    genomes = random_genomes(CRITTER, 120, rng, std=5.0)
    out = forward(unflatten(CRITTER, genomes), rng.uniform(-1, 1, size=(120, 16)))
    assert np.all(np.abs(out) <= 1)


def test_batch_shapes():
    rng = np.random.default_rng(4)
    out = forward(unflatten(CRITTER, random_genomes(CRITTER, 120, rng)), np.zeros((120, 16)))
    assert out.shape == (120, 2)


def test_batch_equals_one_at_a_time():
    rng = np.random.default_rng(5)
    genomes = random_genomes(CRITTER, 120, rng)
    inputs = rng.uniform(-1, 1, size=(120, 16))

    batch = forward(unflatten(CRITTER, genomes), inputs)
    alone = np.concatenate(
        [forward(unflatten(CRITTER, genomes[k : k + 1]), inputs[k : k + 1]) for k in range(120)]
    )
    assert np.array_equal(batch, alone)


# --- hidden activations (S7) ---


def test_hidden_layer_of_one_brain():
    rng = np.random.default_rng(9)
    genome = random_genomes(CRITTER, 1, rng)
    inputs = rng.uniform(-1, 1, size=(1, 16))
    weights = unflatten(CRITTER, genome)

    hidden, outputs = layers(weights, inputs)

    w1 = genome[0, :256].astype(np.float64).reshape(16, 16)
    b1 = genome[0, 256:272].astype(np.float64)
    by_hand = np.tanh(inputs[0] @ w1 + b1)
    assert hidden.shape == (1, 16)
    assert hidden[0] == pytest.approx(by_hand, abs=1e-6)
    assert outputs.shape == (1, 2)
    assert np.array_equal(outputs, forward(weights, inputs))


def test_hidden_layers_of_many_brains_at_once():
    rng = np.random.default_rng(10)
    genomes = random_genomes(CRITTER, 120, rng)
    inputs = rng.uniform(-1, 1, size=(120, 16))

    hidden, outputs = layers(unflatten(CRITTER, genomes), inputs)

    assert hidden.shape == (120, 16)
    assert np.array_equal(outputs, forward(unflatten(CRITTER, genomes), inputs))
    for k in range(120):
        alone_hidden, alone_outputs = layers(
            unflatten(CRITTER, genomes[k : k + 1]), inputs[k : k + 1]
        )
        assert np.array_equal(hidden[k : k + 1], alone_hidden)
        assert np.array_equal(outputs[k : k + 1], alone_outputs)


def test_hidden_layer_of_another_size():
    arch = Architecture(16, 8, 2)
    rng = np.random.default_rng(11)
    hidden, outputs = layers(
        unflatten(arch, random_genomes(arch, 3, rng)), rng.uniform(-1, 1, size=(3, 16))
    )
    assert hidden.shape == (3, 8)
    assert outputs.shape == (3, 2)


# --- 2.3 generation-0 initialization ---


def test_distribution_of_genes():
    genes = random_genomes(CRITTER, 120, np.random.default_rng(6))
    assert genes.shape == (120, 306)
    assert genes.dtype == np.float32
    assert abs(genes.mean()) < 0.02
    assert abs(genes.std() - 0.5) < 0.02


def test_same_seed_same_genomes():
    a = random_genomes(CRITTER, 40, np.random.default_rng(7))
    b = random_genomes(CRITTER, 40, np.random.default_rng(7))
    c = random_genomes(CRITTER, 40, np.random.default_rng(8))
    assert np.array_equal(a, b)
    assert not np.array_equal(a, c)


# --- independence from the farm: the brain and the genetic algorithm ---

SCRIPT = """
import sys
import numpy as np
from farm.neuro.brain import Architecture, forward, layers, random_genomes, unflatten
from farm.neuro.genetic import GeneticParams, next_generation

arch = Architecture(16, 16, 2)
genomes = random_genomes(arch, 120, np.random.default_rng(0))
out = forward(unflatten(arch, genomes), np.zeros((120, 16)))
hidden, _ = layers(unflatten(arch, genomes), np.zeros((120, 16)))
assert hidden.shape == (120, 16)
bred = next_generation(genomes[:40], np.arange(40.0), np.random.default_rng(1), GeneticParams())
assert bred.shape == (40, arch.genome_size)
forbidden = ("farm.sim", "farm.config", "farm.render", "farm.evolution", "farm.runs", "pygame")
loaded = sorted(m for m in sys.modules if m.startswith(forbidden))
assert not loaded, f"the brain or the genetic algorithm loaded: {loaded}"
print("ok", out.shape)
"""


def test_brain_alone():
    result = subprocess.run(
        [sys.executable, "-c", SCRIPT], capture_output=True, text=True, timeout=60
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "ok (120, 2)"
