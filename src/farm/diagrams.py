"""Diagrams of a run's evolved brains for the slides, drawn from its real genomes.

Five SVG diagrams. Four come from the best genomes of the run's last generation (`best.npz`):

    network    the first species' best critter's network: inputs, hidden neurons and
               outputs, one line per weight, colored by sign as in the brain view
    genome     the same critter's genome: its four weight blocks in their matrix shapes, and
               the same genes as one flat vector
    crossover  the first species' two best genomes and a child of the training's own uniform
               crossover, gene by gene, each child gene marked with the parent it came from
    mutation   that child before and after the training's own mutation

and one explains the brain's squashing function, the same for every run:

    activations  tanh, which the brain uses, beside two other common activation functions,
                 the sigmoid and ReLU, on the same scale

Crossover and mutation run `farm.neuro.genetic` with a fixed seed, so drawing the same run
twice writes identical files. Colors, sensor groups and labels come from the brain view, so a
diagram and the videos cannot disagree; that import brings in pygame, but no window opens.
"""

from dataclasses import dataclass
from pathlib import Path

import matplotlib
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.patches import Circle, Rectangle

from farm import charts
from farm.config import FarmConfig
from farm.neuro import genetic
from farm.neuro.brain import Architecture, unflatten
from farm.render.brain_view import (
    FULL_WEIGHT,
    GROUPS,
    NEGATIVE,
    NEUTRAL,
    NODE_OUTLINE,
    POSITIVE,
    ROW_LABELS,
    input_units,
)
from farm.runs import Run
from farm.sim.critters import architecture

DIAGRAMS = ("network", "genome", "crossover", "mutation", "activations")
"""The diagrams `write_diagrams` draws, each written as `<name>.svg`."""

DIAGRAM_SEED = 6
"""Seed of the crossover and the mutation drawn. Chosen so that the genes shown hold a few
visible mutations (four), not none."""
WINDOW = 24
"""Genes shown by the crossover and mutation diagrams, from the first: enough to read."""

DISPLAY_DPI = 96
"""Figures are sized in pixels of the 1920 × 1080 slide they go on, at this many per inch, so
that a font size in points reads at 4/3 as many pixels there."""

INK = charts.INK
INK_2 = charts.INK_2
SURFACE = charts.SURFACE
ON_FILL = charts.ON_FILL

LABEL_SIZE = 17
"""Group, column and row titles, in points."""
SMALL_SIZE = 14
"""Sensor rows, legends, block counts and gene values, in points."""

EDGE_CURVE = 2.0
"""Line strength grows as the square of a weight's share of `FULL_WEIGHT`, so that weak
weights recede and the strong ones show the network's structure. (The brain view in the
videos grows linearly: it is small, and shows one critter among many.)"""
EDGE_WIDTH = (0.6, 4.0)
"""Line width from a weight of 0 to `FULL_WEIGHT`, in slide pixels."""
EDGE_ALPHA = (0.05, 0.9)
"""Line opacity from a weight of 0 to `FULL_WEIGHT`."""
FADED = 0.3
"""Opacity of a parent's gene that the child did not take."""


class DiagramError(ValueError):
    """The diagrams cannot be drawn from the run as it is on disk."""


def _hex(rgb: tuple[int, int, int]) -> str:
    return "#{:02x}{:02x}{:02x}".format(*rgb)


def gene_color(value: float) -> str:
    """A gene's color: gray at 0, toward blue for positive values and red for negative ones,
    fully colored from `FULL_WEIGHT` on."""
    t = min(abs(float(value)) / FULL_WEIGHT, 1.0)
    pole = POSITIVE if value > 0 else NEGATIVE
    return _hex(tuple(round(n + (p - n) * t) for n, p in zip(NEUTRAL, pole, strict=True)))


def edge_style(weight: float) -> tuple[str, float, float]:
    """(color, opacity, width in slide pixels) of a weight's line in the network diagram."""
    t = min(abs(float(weight)) / FULL_WEIGHT, 1.0) ** EDGE_CURVE
    color = _hex(POSITIVE if weight >= 0 else NEGATIVE)
    alpha = EDGE_ALPHA[0] + (EDGE_ALPHA[1] - EDGE_ALPHA[0]) * t
    width = EDGE_WIDTH[0] + (EDGE_WIDTH[1] - EDGE_WIDTH[0]) * t
    return color, alpha, width


# --- the genomes drawn ---


@dataclass(frozen=True, eq=False)
class Genomes:
    """The genomes the diagrams draw: the first species' two best of the last generation."""

    species: str
    generation: int
    arch: Architecture
    best: np.ndarray
    """The best genome, shape (genome_size,)."""
    second: np.ndarray
    """The second best."""
    config: FarmConfig


def load_genomes(run: Run) -> Genomes:
    """The first species' two best genomes of the run's last generation, from `best.npz`."""
    if not (run.path / "best.npz").is_file():
        raise DiagramError(f"{run.path} has no best.npz: train it to the end first")
    saved = run.best()
    species = saved.names[0]
    genomes = saved.genomes[species]
    if len(genomes) < 2:
        raise DiagramError(f"{run.path}/best.npz holds fewer than two genomes per species")
    arch = architecture(run.config)
    return Genomes(species, saved.generation, arch, genomes[0], genomes[1], run.config)


@dataclass(frozen=True, eq=False)
class Breeding:
    """A child of the two best genomes, before and after mutation."""

    parent_a: np.ndarray
    parent_b: np.ndarray
    origin: np.ndarray
    """For each child gene, 0 if it came from parent A, 1 if from parent B."""
    child: np.ndarray
    """The child after crossover."""
    mutant: np.ndarray
    """The child after mutation."""
    rate: float
    std: float


def breed(genomes: Genomes, seed: int = DIAGRAM_SEED) -> Breeding:
    """Crossover of the two best genomes, then mutation of the child, as training does them,
    with the run's mutation rate and noise. Which parent each gene came from is found by the
    same crossover, with the same seed, of a genome of zeros and one of ones."""
    params = genomes.config.evolution.genetic_params()
    size = genomes.best.shape[0]
    origin = genetic.crossover(np.zeros(size), np.ones(size), np.random.default_rng(seed))
    rng = np.random.default_rng(seed)
    child = genetic.crossover(genomes.best, genomes.second, rng)
    mutant = genetic.mutate(child, rng, params.mutation_rate, params.mutation_std)
    return Breeding(
        genomes.best,
        genomes.second,
        origin.astype(int),
        child,
        mutant,
        params.mutation_rate,
        params.mutation_std,
    )


# --- drawing ---


def _canvas(width: int, height: int) -> tuple[Figure, "matplotlib.axes.Axes"]:
    """A figure of `width` × `height` slide pixels, with one axes covering it whose data
    coordinates are those pixels, y pointing down."""
    figure = Figure(figsize=(width / DISPLAY_DPI, height / DISPLAY_DPI))
    FigureCanvasAgg(figure)  # measures text while laying out
    ax = figure.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, width)
    ax.set_ylim(height, 0)
    ax.set_axis_off()
    return figure, ax


def _px(pixels: float) -> float:
    """A length in slide pixels, in points."""
    return pixels * 72 / DISPLAY_DPI


MARGIN = 8
"""Space left free at a diagram's edges, in slide pixels."""

NETWORK_SIZE = (960, 860)
NETWORK_X = {"group": 120, "row": 318, "input": 344, "hidden": 600, "output": 800, "out_label": 828}
NETWORK_TOP, NETWORK_BOTTOM = 130, 760
NODE_RADIUS = 9


def network_figure(genomes: Genomes) -> Figure:
    """The best critter's network: 16 inputs in their sensor groups, the hidden layer and
    the outputs, and a line for every weight, weakest first so the strong ones are on top."""
    arch = genomes.arch
    weights = unflatten(arch, genomes.best[np.newaxis])
    w1, w2 = weights.w1[0], weights.w2[0]
    width, height = NETWORK_SIZE
    figure, ax = _canvas(width, height)
    x = NETWORK_X

    units = input_units()
    span = NETWORK_BOTTOM - NETWORK_TOP
    inputs = [NETWORK_TOP + span * u / units[-1] for u in units]
    hidden = list(np.linspace(NETWORK_TOP, NETWORK_BOTTOM, arch.hidden))
    middle = (NETWORK_TOP + NETWORK_BOTTOM) / 2
    outputs = [middle - 90, middle + 90][: arch.outputs]

    ax.text(
        MARGIN,
        24,
        f"The best {genomes.species} of generation {genomes.generation}: one line per weight",
        color=INK_2,
        fontsize=SMALL_SIZE,
        va="center",
    )
    for key, text in (
        ("input", f"{arch.inputs} inputs"),
        ("hidden", f"{arch.hidden} hidden"),
        ("output", f"{arch.outputs} outputs"),
    ):
        ax.text(x[key], 84, text, color=INK, fontsize=LABEL_SIZE, ha="center", va="center")

    lines = [
        (float(w1[i, j]), f"weight-w1-{i}-{j}", (x["input"], inputs[i]), (x["hidden"], hidden[j]))
        for i in range(arch.inputs)
        for j in range(arch.hidden)
    ] + [
        (float(w2[j, k]), f"weight-w2-{j}-{k}", (x["hidden"], hidden[j]), (x["output"], outputs[k]))
        for j in range(arch.hidden)
        for k in range(arch.outputs)
    ]
    lines.sort(key=lambda line: abs(line[0]))
    for weight, gid, (x0, y0), (x1, y1) in lines:
        color, alpha, line_width = edge_style(weight)
        ax.plot(
            [x0, x1],
            [y0, y1],
            color=color,
            alpha=alpha,
            linewidth=_px(line_width),
            solid_capstyle="round",
            gid=gid,
            zorder=1,
        )

    for kind, column, ys in (("input", x["input"], inputs), ("hidden", x["hidden"], hidden)):
        for n, y in enumerate(ys):
            _node(ax, column, y, f"{kind}-{n}")
    for n, y in enumerate(outputs):
        _node(ax, x["output"], y, f"output-{n}")

    row = 0
    for label, _, count in GROUPS:
        rows = inputs[row : row + count]
        ax.text(
            x["group"],
            sum(rows) / count,
            label,
            color=INK,
            fontsize=LABEL_SIZE,
            ha="right",
            va="center",
        )
        if count > 1:
            for y, name in zip(rows, ROW_LABELS, strict=True):
                ax.text(
                    x["row"], y, name, color=INK_2, fontsize=SMALL_SIZE, ha="right", va="center"
                )
        row += count
    for y, name in zip(outputs, ("turn", "throttle"), strict=False):
        ax.text(x["out_label"], y, name, color=INK, fontsize=LABEL_SIZE, va="center")

    _sign_legend(ax, MARGIN, height - 34)
    return figure


def _node(ax, x: float, y: float, gid: str) -> None:
    ax.add_patch(
        Circle(
            (x, y),
            NODE_RADIUS,
            facecolor=_hex(NEUTRAL),
            edgecolor=_hex(NODE_OUTLINE),
            linewidth=_px(1.5),
            zorder=3,
            gid=gid,
        )
    )


def _sign_legend(ax, x: float, y: float) -> None:
    """What the line colors and widths mean."""
    for color, text in ((POSITIVE, "positive weight"), (NEGATIVE, "negative weight")):
        ax.plot([x, x + 36], [y, y], color=_hex(color), linewidth=_px(4), solid_capstyle="round")
        label = ax.text(x + 48, y, text, color=INK_2, fontsize=SMALL_SIZE, va="center")
        x += 48 + _text_width(label) + 40
    ax.text(
        x, y, "thicker and brighter: a larger weight", color=INK_2, fontsize=SMALL_SIZE, va="center"
    )


def _text_width(text) -> float:
    """A text's width in slide pixels, as drawn."""
    figure = text.get_figure()
    renderer = figure.canvas.get_renderer()
    return text.get_window_extent(renderer).width * DISPLAY_DPI / figure.dpi


GENOME_SIZE = (1728, 660)
MATRIX_CELL = 22
"""Side of a gene in the matrix blocks, in slide pixels."""
MATRIX_GAP = 12
"""Space between a weight block and its bias row."""
W1_LEFT, W2_LEFT, MATRIX_TOP = 600, 1110, 64
STRIP = (60, 1668, 540, 36)
"""Left, right, top and height of the flat strip of genes."""


def genome_figure(genomes: Genomes) -> Figure:
    """The best critter's genome twice: its four blocks in their matrix shapes, then the same
    genes as one flat strip, in genome order. Both are colored by gene value."""
    arch = genomes.arch
    genes = genomes.best
    i, h, o = arch.inputs, arch.hidden, arch.outputs
    width, height = GENOME_SIZE
    figure, ax = _canvas(width, height)
    c = MATRIX_CELL

    # Where each block starts in the genome, and its shape in rows and columns.
    w1_start, b1_start, w2_start, b2_start = np.cumsum([0, i * h, h, h * o])
    blocks = (
        ("w1", "input \u2192 hidden weights", w1_start, i, h, W1_LEFT, MATRIX_TOP),
        ("b1", "hidden biases", b1_start, 1, h, W1_LEFT, MATRIX_TOP + i * c + MATRIX_GAP),
        ("w2", "hidden \u2192 output weights", w2_start, h, o, W2_LEFT, MATRIX_TOP),
        ("b2", "output biases", b2_start, 1, o, W2_LEFT, MATRIX_TOP + h * c + MATRIX_GAP),
    )
    axes = {"w1": ("inputs", "hidden"), "w2": ("hidden", "outputs")}  # a block's rows, columns
    for name, meaning, start, rows, cols, left, top in blocks:
        for k in range(rows * cols):
            r, col = divmod(k, cols)
            _cell(ax, left + col * c, top + r * c, c, c, genes[start + k], f"matrix-{start + k}")
        count = rows * cols
        if name in axes:
            row_name, col_name = axes[name]
            shape = f"{rows} {row_name} \u00d7 {cols} {col_name} = {count} genes"
        else:
            shape = f"{count} genes"
        on_left = name in ("w1", "b1")
        x = left - 20 if on_left else left + cols * c + 20
        y = top + rows * c / 2
        ha = "right" if on_left else "left"
        ax.text(x, y - 14, f"{name}: {meaning}", color=INK, fontsize=LABEL_SIZE, ha=ha, va="center")
        ax.text(
            x,
            y + 16,
            shape,
            color=INK_2,
            fontsize=SMALL_SIZE,
            ha=ha,
            va="center",
            gid=f"count-{name}",
        )

    left, right, top, strip_h = STRIP
    step = (right - left) / genes.shape[0]
    for k, value in enumerate(genes):
        _cell(ax, left + k * step, top, step, strip_h, value, f"strip-{k}", gap=0)
    ax.text(
        left,
        top - 22,
        f"the same {genes.shape[0]} genes, one after another: what crossover and mutation see",
        color=INK,
        fontsize=LABEL_SIZE,
        va="center",
        gid="count-genome",
    )
    for name, _, start, rows, cols, *_ in blocks:
        x0, x1 = left + start * step, left + (start + rows * cols) * step
        _bracket(ax, x0, x1, top + strip_h + 10)
        anchor = "right" if name == "b2" else "center"
        x = x1 if name == "b2" else (x0 + x1) / 2
        y = top + strip_h + 34 + (24 if name == "b2" else 0)
        ax.text(
            x,
            y,
            f"{name} \u00b7 {rows * cols}",
            color=INK_2,
            fontsize=SMALL_SIZE,
            ha=anchor,
            va="center",
        )

    _value_legend(ax, 1400, MATRIX_TOP + 8)
    return figure


def _cell(ax, x, y, w, h, value, gid, gap=2.0, alpha=1.0, outline=None) -> Rectangle:
    """One gene: a rectangle colored by its value, inset by `gap` slide pixels."""
    cell = Rectangle(
        (x + gap / 2, y + gap / 2),
        w - gap,
        h - gap,
        facecolor=gene_color(value),
        edgecolor=outline or "none",
        linewidth=_px(3) if outline else 0,
        alpha=alpha,
        gid=gid,
        zorder=2,
    )
    ax.add_patch(cell)
    return cell


def _bracket(ax, x0: float, x1: float, y: float) -> None:
    """A thin bracket under `x0` to `x1`, its ends turned up."""
    ax.plot([x0 + 1, x0 + 1, x1 - 1, x1 - 1], [y - 6, y, y, y - 6], color=INK_2, linewidth=_px(1.5))


def _value_legend(ax, x: float, y: float) -> None:
    """The gene color scale, from -FULL_WEIGHT to +FULL_WEIGHT."""
    steps, w = 41, 7
    for n in range(steps):
        value = -FULL_WEIGHT + 2 * FULL_WEIGHT * n / (steps - 1)
        ax.add_patch(
            Rectangle((x + n * w, y + 30), w, 18, facecolor=gene_color(value), edgecolor="none")
        )
    ax.text(x, y, "gene value", color=INK_2, fontsize=SMALL_SIZE, va="center")
    for n, text in (
        (0, f"\u2264 -{FULL_WEIGHT:g}"),
        (steps // 2, "0"),
        (steps - 1, f"\u2265 +{FULL_WEIGHT:g}"),
    ):
        ha = "left" if n == 0 else "right" if n == steps - 1 else "center"
        x_text = x + n * w + (0 if n == 0 else w if n == steps - 1 else w / 2)
        ax.text(x_text, y + 68, text, color=INK_2, fontsize=SMALL_SIZE, ha=ha, va="center")


ROW_LABEL_RIGHT = 150
GENES_LEFT = 172
GENE_PITCH = (1728 - GENES_LEFT) / WINDOW
GENE_HEIGHT = 58
VALUE_SIZE = 15
"""A gene's value inside its cell, in points."""
LETTER_SIZE = 21
"""The parent's letter under a child gene, in points."""
CROSSOVER_SIZE = (1728, 350)
MUTATION_SIZE = (1728, 310)


def _window_title(ax, title: str, size: int) -> None:
    ax.text(MARGIN, 22, title, color=INK, fontsize=LABEL_SIZE, va="center", gid="title")
    ax.text(
        CROSSOVER_SIZE[0] - MARGIN,
        22,
        f"genes 0\u2013{WINDOW - 1} of {size}",
        color=INK_2,
        fontsize=SMALL_SIZE,
        ha="right",
        va="center",
        gid="window",
    )


def _gene_row(ax, name: str, label: str, genes, y: float, faded=None, outlined=()) -> None:
    """One row of the window: a label, then each gene as a colored cell with its value."""
    ax.text(
        ROW_LABEL_RIGHT,
        y + GENE_HEIGHT / 2,
        label,
        color=INK,
        fontsize=LABEL_SIZE,
        ha="right",
        va="center",
    )
    for k in range(WINDOW):
        alpha = FADED if faded is not None and faded[k] else 1.0
        x = GENES_LEFT + k * GENE_PITCH
        _cell(
            ax,
            x,
            y,
            GENE_PITCH,
            GENE_HEIGHT,
            genes[k],
            f"{name}-{k}",
            gap=6,
            alpha=alpha,
            outline=INK if k in outlined else None,
        )
        ax.text(
            x + GENE_PITCH / 2,
            y + GENE_HEIGHT / 2,
            f"{genes[k]:.2f}",
            color=ON_FILL,
            alpha=alpha,
            fontsize=VALUE_SIZE,
            ha="center",
            va="center",
            gid=f"value-{name}-{k}",
            zorder=3,
        )


def crossover_figure(breeding: Breeding) -> Figure:
    """Two parents and their child, gene by gene, over the first `WINDOW` genes. The genes a
    parent did not pass on are faded, and a letter under each child gene names its parent."""
    figure, ax = _canvas(*CROSSOVER_SIZE)
    size = breeding.child.shape[0]
    _window_title(
        ax, "Crossover: each gene of the child comes from parent A or parent B, at random", size
    )
    origin = breeding.origin
    _gene_row(ax, "parent-a", "parent A", breeding.parent_a, 56, faded=origin != 0)
    _gene_row(ax, "parent-b", "parent B", breeding.parent_b, 124, faded=origin != 1)
    _gene_row(ax, "child", "child", breeding.child, 214)
    for k in range(WINDOW):
        ax.text(
            GENES_LEFT + (k + 0.5) * GENE_PITCH,
            214 + GENE_HEIGHT + 34,
            "AB"[origin[k]],
            color=INK,
            fontsize=LETTER_SIZE,
            ha="center",
            va="center",
            gid=f"origin-{k}",
        )
    return figure


def mutation_figure(breeding: Breeding) -> Figure:
    """The child before and after mutation, over the first `WINDOW` genes. Mutated genes are
    outlined, with their change under them."""
    figure, ax = _canvas(*MUTATION_SIZE)
    size = breeding.child.shape[0]
    rule = (
        f"Mutation: each gene, with probability {breeding.rate:g}, gets noise from "
        f"N(0, {breeding.std:g})"
    )
    _window_title(ax, rule, size)
    changed = np.flatnonzero(breeding.mutant[:WINDOW] != breeding.child[:WINDOW])
    _gene_row(ax, "before", "before", breeding.child, 56, outlined=set(changed))
    _gene_row(ax, "after", "after", breeding.mutant, 140, outlined=set(changed))
    for k in changed:
        change = float(breeding.mutant[k]) - float(breeding.child[k])
        ax.text(
            GENES_LEFT + (k + 0.5) * GENE_PITCH,
            140 + GENE_HEIGHT + 30,
            f"{change:+.2f}",
            color=INK,
            fontsize=VALUE_SIZE,
            ha="center",
            va="center",
            gid=f"change-{k}",
        )
    ax.text(
        MARGIN,
        MUTATION_SIZE[1] - 22,
        "outlined: the genes that mutated, with their change",
        color=INK_2,
        fontsize=SMALL_SIZE,
        va="center",
    )
    return figure


@dataclass(frozen=True)
class Activation:
    """An activation function as the `activations` diagram draws it."""

    key: str
    name: str
    formula: str
    """Mathtext."""
    function: object
    """numpy-vectorized: values in, values out."""
    bounds: tuple[float, ...]
    """The output's limits, each drawn as a dashed guide."""
    output: str
    """What the output can be."""
    use: str
    """Where it is used."""


def _sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


def _relu(x):
    return np.maximum(0.0, x)


ACTIVATIONS = (
    Activation(
        "tanh",
        "tanh",
        r"$\tanh(x) = \dfrac{e^{x} - e^{-x}}{e^{x} + e^{-x}}$",
        np.tanh,
        (-1.0, 1.0),
        "between \u22121 and +1, centered on 0",
        "used in both layers of the brain",
    ),
    Activation(
        "sigmoid",
        "sigmoid",
        r"$\sigma(x) = \dfrac{1}{1 + e^{-x}}$",
        _sigmoid,
        (0.0, 1.0),
        "between 0 and 1, never negative",
        "the classic, for probabilities",
    ),
    Activation(
        "relu",
        "ReLU",
        r"$\mathrm{ReLU}(x) = \max(0,\ x)$",
        _relu,
        (0.0,),
        "0 for negative x, no upper limit",
        "the default in deep learning",
    ),
)
"""The three functions, left to right. Only tanh, the brain's, is drawn in color."""

ACTIVATION_SIZE = (1728, 480)
PLOT_UNIT = 70
"""Slide pixels per unit, on both axes and in every panel, so the curves compare."""
PLOT_X = (-2.6, 2.6)
PLOT_Y = (-1.3, 2.6)
PLOT_TOP = 118
CURVE_POINTS = 241


def plot_point(panel: int, x, y) -> tuple:
    """Where (x, y) of panel `panel` lands on the `activations` figure, in slide pixels."""
    center = ACTIVATION_SIZE[0] / len(ACTIVATIONS) * (panel + 0.5)
    return center + np.asarray(x) * PLOT_UNIT, PLOT_TOP + (PLOT_Y[1] - np.asarray(y)) * PLOT_UNIT


def activation_figure() -> Figure:
    """tanh, the sigmoid and ReLU side by side, each with its formula, its output's limits as
    dashed guides, what the output can be and where the function is used."""
    width, height = ACTIVATION_SIZE
    figure, ax = _canvas(width, height)
    for panel, act in enumerate(ACTIVATIONS):
        center, _ = plot_point(panel, 0.0, 0.0)
        ours = act.key == "tanh"
        ax.text(center, 22, act.name, color=INK, fontsize=LABEL_SIZE + 2, ha="center", va="center")
        ax.text(
            center,
            74,
            act.formula,
            color=INK_2,
            fontsize=SMALL_SIZE + 1,
            ha="center",
            va="center",
            gid=f"formula-{act.key}",
        )

        (left, x_axis), (right, _) = (
            plot_point(panel, PLOT_X[0] - 0.2, 0.0),
            plot_point(panel, PLOT_X[1] + 0.2, 0.0),
        )
        (_, top), (_, bottom) = plot_point(panel, 0.0, PLOT_Y[1]), plot_point(panel, 0.0, PLOT_Y[0])
        ax.plot([left, right], [x_axis, x_axis], color=charts.AXIS, linewidth=_px(1.5))
        ax.plot([center, center], [top, bottom], color=charts.AXIS, linewidth=_px(1.5))
        ax.text(right + 8, x_axis, "x", color=INK_2, fontsize=SMALL_SIZE, va="center")

        for bound in act.bounds:
            (x0, y), (x1, _) = (
                plot_point(panel, PLOT_X[0], bound),
                plot_point(panel, PLOT_X[1], bound),
            )
            if bound != 0.0:
                ax.plot(
                    [x0, x1],
                    [y, y],
                    color=INK_2,
                    linewidth=_px(1.2),
                    linestyle=(0, (4, 4)),
                    gid=f"guide-{act.key}-{bound:g}",
                )
            label = "0" if bound == 0.0 else f"{bound:+g}".replace("-", "\u2212")
            ax.text(x0 - 10, y, label, color=INK_2, fontsize=SMALL_SIZE, ha="right", va="center")

        xs = np.linspace(*PLOT_X, CURVE_POINTS)
        ys = act.function(xs)
        keep = ys <= PLOT_Y[1]
        px, py = plot_point(panel, xs[keep], ys[keep])
        color = _hex(POSITIVE) if ours else INK
        ax.plot(
            px,
            py,
            color=color,
            linewidth=_px(4),
            solid_capstyle="round",
            zorder=3,
            gid=f"curve-{act.key}",
        )

        ax.text(
            center,
            height - 50,
            act.output,
            color=INK,
            fontsize=SMALL_SIZE + 1,
            ha="center",
            va="center",
            gid=f"output-{act.key}",
        )
        ax.text(
            center,
            height - 20,
            act.use,
            color=INK if ours else INK_2,
            fontsize=SMALL_SIZE,
            ha="center",
            va="center",
            gid=f"use-{act.key}",
        )
    return figure


def draw_diagrams(run: Run) -> dict[str, Figure]:
    """The run's diagrams by name, drawn under the charts' style. Raises `DiagramError`."""
    genomes = load_genomes(run)
    breeding = breed(genomes)
    with matplotlib.rc_context(charts.STYLE):
        return {
            "network": network_figure(genomes),
            "genome": genome_figure(genomes),
            "crossover": crossover_figure(breeding),
            "mutation": mutation_figure(breeding),
            "activations": activation_figure(),
        }


def write_diagrams(run: Run, out_dir: Path) -> list[Path]:
    """Draw the run's diagrams into `out_dir` as SVG; return the files written. Nothing is
    written when the run has no `best.npz` (`DiagramError`)."""
    figures = draw_diagrams(run)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    with matplotlib.rc_context(charts.STYLE):
        for name in DIAGRAMS:
            path = out_dir / f"{name}.svg"
            figures[name].savefig(path, format="svg", metadata={"Date": None})
            written.append(path)
    return written
