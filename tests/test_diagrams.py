"""Diagrams of a run's best genomes (spec `genome-diagrams`): the figures and `farm diagrams`."""

import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

REFERENCE = Path(__file__).resolve().parents[1] / "reference"
DIAGRAM_FILES = ["activations.svg", "crossover.svg", "genome.svg", "mutation.svg", "network.svg"]


@pytest.fixture(scope="module")
def genomes():
    from farm.diagrams import load_genomes
    from farm.runs import load_run

    return load_genomes(load_run(REFERENCE))


@pytest.fixture(scope="module")
def breeding(genomes):
    from farm.diagrams import breed

    return breed(genomes)


@pytest.fixture(scope="module")
def figures():
    from farm.diagrams import draw_diagrams
    from farm.runs import load_run

    return draw_diagrams(load_run(REFERENCE))


def by_gid(figure, pattern: str) -> dict[str, object]:
    """The figure's artists whose gid matches `pattern` in full, by gid."""
    found = figure.findobj(lambda a: bool(re.fullmatch(pattern, a.get_gid() or "")))
    return {a.get_gid(): a for a in found}


def hex_of(color) -> str:
    from matplotlib.colors import to_hex

    return to_hex(color, keep_alpha=False)


# --- the genomes drawn ---


def test_the_genomes_are_the_best_birds(genomes):
    from farm.runs import load_run

    saved = load_run(REFERENCE).best()
    assert genomes.species == "bird" and genomes.generation == 299
    assert np.array_equal(genomes.best, saved.genomes["bird"][0])
    assert np.array_equal(genomes.second, saved.genomes["bird"][1])
    assert genomes.arch.genome_size == 306


def test_a_run_without_best_genomes(tmp_path):
    from farm.diagrams import DiagramError, load_genomes
    from farm.runs import load_run

    run = tmp_path / "run"
    run.mkdir()
    shutil.copy(REFERENCE / "config.json", run)
    with pytest.raises(DiagramError, match="has no best.npz"):
        load_genomes(load_run(run))


def test_gene_colors():
    from farm.diagrams import gene_color
    from farm.render.brain_view import NEGATIVE, NEUTRAL, POSITIVE

    def hex_rgb(rgb):
        return "#{:02x}{:02x}{:02x}".format(*rgb)

    assert gene_color(0.0) == hex_rgb(NEUTRAL)
    assert gene_color(2.0) == gene_color(7.5) == hex_rgb(POSITIVE)
    assert gene_color(-2.0) == gene_color(-3.0) == hex_rgb(NEGATIVE)
    assert gene_color(1.0) not in (gene_color(0.0), gene_color(2.0))


# --- the network ---


def test_reading_the_network_diagram(figures):
    network = figures["network"]
    assert len(by_gid(network, r"input-\d+")) == 16
    assert len(by_gid(network, r"hidden-\d+")) == 16
    assert len(by_gid(network, r"output-\d+")) == 2
    assert len(by_gid(network, r"weight-w[12]-\d+-\d+")) == 288
    texts = {t.get_text() for t in network.axes[0].texts}
    groups = {"apple", "fox 1", "fox 2", "fence", "neighbor", "energy", "turn", "throttle"}
    assert groups <= texts
    assert {"left-right", "behind-ahead", "far-near"} <= texts


def test_each_line_is_colored_by_its_weight(figures, genomes):
    from farm.neuro.brain import unflatten
    from farm.render.brain_view import NEGATIVE, POSITIVE

    weights = unflatten(genomes.arch, genomes.best[np.newaxis])
    blue, red = ("#{:02x}{:02x}{:02x}".format(*c) for c in (POSITIVE, NEGATIVE))
    lines = by_gid(figures["network"], r"weight-w[12]-\d+-\d+")
    for gid, line in lines.items():
        _, block, a, b = gid.split("-")
        w = (weights.w1 if block == "w1" else weights.w2)[0][int(a), int(b)]
        assert hex_of(line.get_color()) == (blue if w >= 0 else red), gid


def test_strong_lines_are_drawn_last_and_stand_out(figures, genomes):
    from farm.diagrams import edge_style

    ax = figures["network"].axes[0]
    drawn = [line for line in ax.get_lines() if (line.get_gid() or "").startswith("weight-")]
    widths = [line.get_linewidth() for line in drawn]
    assert widths == sorted(widths)  # weakest first
    assert edge_style(0.0)[1:] < edge_style(1.0)[1:] < edge_style(2.0)[1:]
    assert edge_style(2.0) == edge_style(5.0) and edge_style(-5.0)[1:] == edge_style(5.0)[1:]


# --- the genome ---


def test_reading_the_genome_diagram(figures, genomes):
    from farm.diagrams import gene_color

    genome = figures["genome"]
    for row in ("matrix", "strip"):
        cells = by_gid(genome, rf"{row}-\d+")
        assert len(cells) == 306, row
        for k, value in enumerate(genomes.best):
            assert hex_of(cells[f"{row}-{k}"].get_facecolor()) == gene_color(value), (row, k)
    counts = {t.get_gid(): t.get_text() for t in by_gid(genome, r"count-\w+").values()}
    assert counts == {
        "count-w1": "16 inputs × 16 hidden = 256 genes",
        "count-b1": "16 genes",
        "count-w2": "16 hidden × 2 outputs = 32 genes",
        "count-b2": "2 genes",
        "count-genome": "the same 306 genes, one after another: what crossover and mutation see",
    }


def test_the_genome_is_drawn_in_genome_order(figures):
    from farm.diagrams import MATRIX_CELL

    genome = figures["genome"]
    matrix = by_gid(genome, r"matrix-\d+")
    w1 = [matrix[f"matrix-{k}"].get_xy() for k in range(256)]
    # w1 row by row: gene 16 i + j is input i's weight to hidden neuron j
    for k, (x, y) in enumerate(w1):
        i, j = divmod(k, 16)
        assert (x - w1[0][0], y - w1[0][1]) == (j * MATRIX_CELL, i * MATRIX_CELL), k
    w2 = [matrix[f"matrix-{k}"].get_xy() for k in range(272, 304)]
    for k, (x, y) in enumerate(w2):
        j, o = divmod(k, 2)
        assert (x - w2[0][0], y - w2[0][1]) == (o * MATRIX_CELL, j * MATRIX_CELL), k
    strip = by_gid(genome, r"strip-\d+")
    xs = [strip[f"strip-{k}"].get_x() for k in range(306)]
    assert xs == sorted(xs) and len(set(xs)) == 306


# --- crossover and mutation ---


def test_the_training_operators_make_the_child(genomes, breeding):
    from farm.diagrams import DIAGRAM_SEED
    from farm.neuro import genetic

    rng = np.random.default_rng(DIAGRAM_SEED)
    child = genetic.crossover(genomes.best, genomes.second, rng)
    mutant = genetic.mutate(child, rng, 0.1, 0.2)
    assert np.array_equal(breeding.child, child)
    assert np.array_equal(breeding.mutant, mutant)
    assert (breeding.rate, breeding.std) == (0.1, 0.2)
    parents = np.stack([genomes.best, genomes.second])
    assert np.array_equal(breeding.child, parents[breeding.origin, np.arange(306)])


def test_reading_the_crossover_diagram(figures, breeding):
    crossover = figures["crossover"]
    values = {gid: t.get_text() for gid, t in by_gid(crossover, r"value-[\w-]+-\d+").items()}
    letters = by_gid(crossover, r"origin-\d+")
    cells = by_gid(crossover, r"parent-[ab]-\d+")
    assert len(letters) == 24 and len(values) == 72
    for k in range(24):
        parent = letters[f"origin-{k}"].get_text()
        assert parent in ("A", "B")
        assert values[f"value-child-{k}"] == values[f"value-parent-{parent.lower()}-{k}"], k
        assert values[f"value-child-{k}"] == f"{breeding.child[k]:.2f}", k
        other = "b" if parent == "A" else "a"
        assert cells[f"parent-{parent.lower()}-{k}"].get_alpha() == 1.0
        assert cells[f"parent-{other}-{k}"].get_alpha() < 1.0
    assert {t.get_text() for t in letters.values()} == {"A", "B"}
    assert by_gid(crossover, "window")["window"].get_text() == "genes 0–23 of 306"


def test_reading_the_mutation_diagram(figures, breeding):
    mutation = figures["mutation"]
    after = by_gid(mutation, r"after-\d+")
    outlined = {int(gid.split("-")[1]) for gid, cell in after.items() if cell.get_linewidth() > 0}
    values = {gid: t.get_text() for gid, t in by_gid(mutation, r"value-\w+-\d+").items()}
    differ = {k for k in range(24) if values[f"value-before-{k}"] != values[f"value-after-{k}"]}
    assert outlined == differ
    assert outlined == set(np.flatnonzero(breeding.mutant[:24] != breeding.child[:24]))
    assert 2 <= len(outlined) <= 4
    changes = {gid: t.get_text() for gid, t in by_gid(mutation, r"change-\d+").items()}
    assert changes == {
        f"change-{k}": f"{float(breeding.mutant[k]) - float(breeding.child[k]):+.2f}"
        for k in outlined
    }
    title = by_gid(mutation, "title")["title"].get_text()
    assert "with probability 0.1" in title and "N(0, 0.2)" in title


# --- writing them ---


def test_reading_the_activations_diagram(figures):
    """Each curve is its function, on one scale for all three; only tanh, the brain's, is in
    color, and each output limit has its guide."""
    from farm.diagrams import ACTIVATIONS, PLOT_UNIT, plot_point
    from farm.render.brain_view import POSITIVE

    activations = figures["activations"]
    curves = by_gid(activations, r"curve-\w+")
    assert sorted(curves) == sorted(f"curve-{a.key}" for a in ACTIVATIONS)
    for panel, act in enumerate(ACTIVATIONS):
        line = curves[f"curve-{act.key}"]
        px, py = np.asarray(line.get_xdata()), np.asarray(line.get_ydata())
        center, zero = plot_point(panel, 0.0, 0.0)
        x, y = (px - center) / PLOT_UNIT, (zero - py) / PLOT_UNIT
        np.testing.assert_allclose(y, act.function(x), atol=1e-9)
        assert x.min() < -2 and x.max() > 2, act.key
        drawn = "#{:02x}{:02x}{:02x}".format(*POSITIVE)
        assert (hex_of(line.get_color()) == drawn) == (act.key == "tanh"), act.key
        guides = by_gid(activations, rf"guide-{act.key}-.*")
        assert sorted(guides) == sorted(f"guide-{act.key}-{b:g}" for b in act.bounds if b), act.key
    assert np.tanh(0.5) == ACTIVATIONS[0].function(0.5)


def test_everything_drawn_fits_in_the_figure(figures):
    """Each text, line and cell lies inside its figure, so nothing is cut off on the slide."""
    from matplotlib.backends.backend_agg import FigureCanvasAgg

    for name, figure in figures.items():
        canvas = FigureCanvasAgg(figure)
        canvas.draw()
        renderer = canvas.get_renderer()
        frame = figure.bbox
        (ax,) = figure.axes
        for artist in [*ax.texts, *ax.patches, *ax.lines]:
            box = artist.get_window_extent(renderer)
            inside = (
                box.x0 >= frame.x0 - 0.5
                and box.y0 >= frame.y0 - 0.5
                and box.x1 <= frame.x1 + 0.5
                and box.y1 <= frame.y1 + 0.5
            )
            what = artist.get_text() if hasattr(artist, "get_text") else artist.get_gid()
            assert inside, (name, what)


@pytest.fixture(scope="module")
def reference_diagrams(tmp_path_factory):
    from farm.diagrams import write_diagrams
    from farm.runs import load_run

    out = tmp_path_factory.mktemp("diagrams")
    return out, write_diagrams(load_run(REFERENCE), out)


def test_diagrams_of_the_reference_run(reference_diagrams):
    import xml.etree.ElementTree as ET

    out, written = reference_diagrams
    assert sorted(p.name for p in out.iterdir()) == DIAGRAM_FILES
    assert sorted(written) == sorted(out.iterdir())
    for path in written:
        assert ET.parse(path).getroot().tag.endswith("svg"), path.name


def test_drawing_again(reference_diagrams, tmp_path):
    from farm.diagrams import write_diagrams
    from farm.runs import load_run

    out, _ = reference_diagrams
    write_diagrams(load_run(REFERENCE), tmp_path)
    for path in out.iterdir():
        assert (tmp_path / path.name).read_bytes() == path.read_bytes(), path.name


def test_the_committed_diagrams_are_current(reference_diagrams):
    """`presentation/assets/diagrams/` holds what `farm diagrams --run reference` writes; if
    this fails after a change to the diagrams or the reference run, draw again and commit."""
    out, _ = reference_diagrams
    committed = REFERENCE.parent / "presentation" / "assets" / "diagrams"
    assert sorted(p.name for p in committed.iterdir()) == DIAGRAM_FILES
    for path in out.iterdir():
        assert (committed / path.name).read_bytes() == path.read_bytes(), path.name


# --- farm diagrams ---

FARM = Path(sys.executable).parent / "farm"


def run_diagrams(*args: str):
    return subprocess.run(
        [FARM, "diagrams", *args],
        capture_output=True,
        text=True,
        timeout=120,
        cwd=REFERENCE.parent,
    )


def test_diagrams_command(reference_diagrams, tmp_path):
    out = tmp_path / "diagrams"
    result = run_diagrams("--run", "reference", "--out-dir", str(out))
    assert result.returncode == 0, result.stderr
    assert sorted(p.name for p in out.iterdir()) == DIAGRAM_FILES
    assert result.stdout.count("wrote ") == len(DIAGRAM_FILES)
    made, _ = reference_diagrams
    for name in DIAGRAM_FILES:
        assert (out / name).read_bytes() == (made / name).read_bytes(), name


def test_diagrams_not_a_run(tmp_path):
    out = tmp_path / "diagrams"
    result = run_diagrams("--run", "docs", "--out-dir", str(out))
    assert result.returncode == 1
    assert "not a run directory" in result.stderr and "docs" in result.stderr
    assert not out.exists()


def test_diagrams_of_a_run_without_best_genomes(tmp_path):
    run = tmp_path / "run"
    run.mkdir()
    shutil.copy(REFERENCE / "config.json", run)
    out = tmp_path / "diagrams"
    result = run_diagrams("--run", str(run), "--out-dir", str(out))
    assert result.returncode == 1
    assert "has no best.npz" in result.stderr
    assert not out.exists()
