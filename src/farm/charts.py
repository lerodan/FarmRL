"""Charts of a run for the slides, drawn from its `metrics.csv`.

Three charts, each written as SVG and as a 1920 × 1080 PNG, on a dark background:

    fitness  per species, the best, mean and median seconds alive of each generation
    deaths   per species, how its critters ended each round: caught, starved or alive
    apples   the mean apples eaten per critter, every species on one panel

With one round per generation, values jump from one generation to the next, so every series
is drawn twice: the raw value of each generation, thin and faint, and its trend, a moving
average over 9 generations (`farm.levels.smooth`), solid. The milestone generations of the
videos are marked on every panel. Plotting the same run twice writes identical files.

This module reads only `metrics.csv` and `config.json`, and imports no pygame.
"""

import csv
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import matplotlib
import numpy as np
from matplotlib.figure import Figure
from matplotlib.lines import Line2D

from farm.levels import HALF_WINDOW, smooth
from farm.runs import Run

TREND_GENERATIONS = 2 * HALF_WINDOW + 1
"""How many generations the trend averages over."""


CHARTS = ("fitness", "deaths", "apples")
"""The charts `write_charts` draws, each written as `<name>.svg` and `<name>.png`."""

# The dataviz reference palette, dark mode: the brain view uses the same surface and blue.
SURFACE = "#191919"
INK = "#efefef"
"""Titles."""
ON_FILL = "#ffffff"
"""Labels inside the stacked bands."""
INK_2 = "#9c9c9c"
"""Ticks, axis titles, legend, subtitles and milestone labels."""
GRIDLINE = "#303030"
AXIS = "#474747"
SLOTS = ("#338ced", "#e76624", "#00a888")
"""Categorical slots 1 to 3 (blue, orange, aqua), assigned in each chart's series order. The
dataviz validator passes them all-pairs on `SURFACE`: worst CVD ΔE 12.8, worst normal-vision
ΔE 19.4, every one above 3:1 contrast."""

FIG_SIZE = (12, 6.75)
DPI = 160
"""12 × 6.75 inches at 160 dpi: a 1920 × 1080 PNG, a full 16:9 slide."""
TITLE_X = 0.045
LEGEND_TOP = 0.87
AXES_TOP = 0.72
"""Layout, as fractions of the figure: title and subtitle, the legend's row under them, then
the panels."""
RAW_WIDTH, RAW_ALPHA = 1.0, 0.3
TREND_WIDTH = 2.2
LABEL_GAP = 0.06
"""Least vertical space between two direct labels, as a fraction of the y range."""
MILESTONE_GAP = 0.055
"""Least space between two milestone numbers, as a fraction of the panel's width."""
MILESTONE_NOTE = "dotted: the generations in the videos"
BAND_LABEL_MIN = 3
"""A stacked band at least this many critters thick at the last generation is labeled."""
BAND_ALPHA = 0.45
"""The stacked bands are a muted wash of their color, not a saturated block."""

STYLE = {
    "figure.facecolor": SURFACE,
    "axes.facecolor": SURFACE,
    "savefig.facecolor": SURFACE,
    "text.color": INK,
    "axes.labelcolor": INK_2,
    "axes.titlecolor": INK,
    "axes.titlesize": 15,
    "axes.titlelocation": "left",
    "axes.edgecolor": AXIS,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "axes.grid.axis": "y",
    "axes.axisbelow": True,
    "grid.color": GRIDLINE,
    "grid.linewidth": 0.8,
    "xtick.color": INK_2,
    "ytick.color": INK_2,
    "ytick.major.size": 0,
    "font.family": "DejaVu Sans",
    "font.size": 13,
    "legend.frameon": False,
    "svg.fonttype": "path",
    "svg.hashsalt": "farm",
}
"""Applied while a chart is drawn and saved, without touching matplotlib's global settings."""


class ChartError(ValueError):
    """The charts cannot be drawn from the run as it is on disk."""


@dataclass(frozen=True, eq=False)
class SpeciesSeries:
    """One species' metrics, one value per generation."""

    name: str
    best: np.ndarray
    """Best fitness, in seconds alive."""
    mean: np.ndarray
    median: np.ndarray
    apples: np.ndarray
    """Mean apples eaten per critter."""
    caught: np.ndarray
    """Critters caught by a fox."""
    starved: np.ndarray
    alive: np.ndarray
    """Critters still alive when the round ended."""


@dataclass(frozen=True, eq=False)
class RunSeries:
    """A run's metrics, ready to plot."""

    generations: np.ndarray
    """0 to the last generation in `metrics.csv`."""
    species: tuple[SpeciesSeries, ...]
    """In configuration order."""
    per_species: int
    """Critters per species: the height of every stack in the deaths chart."""
    cap_seconds: float
    """The round's tick cap, in seconds: the most a critter can live."""

    @property
    def last(self) -> int:
        return int(self.generations[-1])


def trend(values: np.ndarray) -> np.ndarray:
    """The moving average over `TREND_GENERATIONS` generations."""
    return smooth(values)


def load_series(run: Run) -> RunSeries:
    """Read the run's `metrics.csv`. Raises `ChartError` when it is missing, has no rows or
    misses some."""
    config = run.config
    names = config.critters.names
    path = run.path / "metrics.csv"
    if not path.is_file():
        raise ChartError(f"{run.path} has no metrics.csv: no generation has finished yet")
    with path.open() as file:
        rows = list(csv.DictReader(file))
    if not rows:
        raise ChartError(f"{path} has no generation yet")
    generations = 1 + max(int(row["generation"]) for row in rows)
    columns = ("best_fitness", "mean_fitness", "median_fitness", "mean_apples", "caught", "starved")
    values = np.full((len(names), len(columns), generations), np.nan)
    for row in rows:
        s, g = names.index(row["species"]), int(row["generation"])
        values[s, :, g] = [float(row[c]) for c in columns]
    if np.isnan(values).any():
        raise ChartError(f"{path} is missing rows")
    per_species = config.critters.per_species
    tps = config.world.ticks_per_second
    species = tuple(
        SpeciesSeries(
            name=name,
            best=values[s, 0] / tps,
            mean=values[s, 1] / tps,
            median=values[s, 2] / tps,
            apples=values[s, 3],
            caught=values[s, 4],
            starved=values[s, 5],
            alive=per_species - values[s, 4] - values[s, 5],
        )
        for s, name in enumerate(names)
    )
    return RunSeries(
        generations=np.arange(generations),
        species=species,
        per_species=per_species,
        cap_seconds=config.round.max_ticks / tps,
    )


def resolve_milestones(series: RunSeries, milestones: Sequence[int | str]) -> list[int]:
    """The milestone generations, with `last` resolved to the run's last generation. Raises
    `ChartError` for a generation past it."""
    resolved = [series.last if m == "last" else int(m) for m in milestones]
    past = [m for m in resolved if m > series.last]
    if past:
        names = ", ".join(str(m) for m in dict.fromkeys(past))
        raise ChartError(f"generation {names} is past the run's last generation, {series.last}")
    return resolved


def write_charts(
    run: Run, out_dir: Path, milestones: Sequence[int | str] = (0, 10, 50, "last")
) -> list[Path]:
    """Draw the run's charts into `out_dir`, as SVG and PNG; return the files written."""
    series = load_series(run)
    marks = resolve_milestones(series, milestones)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    with matplotlib.rc_context(STYLE):
        for name, draw in zip(CHARTS, (fitness_figure, deaths_figure, apples_figure), strict=True):
            figure = draw(series, marks)
            for kind, metadata in (("svg", {"Date": None}), ("png", {"Software": None})):
                path = out_dir / f"{name}.{kind}"
                figure.savefig(path, format=kind, dpi=DPI, metadata=metadata)
                written.append(path)
    return written


def fitness_figure(series: RunSeries, milestones: Sequence[int]) -> Figure:
    """One panel per species: best, mean and median seconds alive, under the tick cap."""
    stats = (("mean", "mean"), ("median", "median"), ("best", "best"))
    figure, axes = _panels(
        series,
        "Seconds alive per generation",
        f"{series.per_species} critters per species  ·  "
        f"faint: each generation  ·  solid: average over {TREND_GENERATIONS} generations  ·  "
        f"{MILESTONE_NOTE}",
        [label for label, _ in stats],
    )
    for ax, species in zip(axes, series.species, strict=True):
        for color, (_, field) in zip(SLOTS, stats, strict=True):
            _raw_and_trend(ax, series.generations, getattr(species, field), color)
        ax.axhline(series.cap_seconds, color=INK_2, linewidth=0.9, linestyle=(0, (5, 4)))
        ax.set_ylim(0, series.cap_seconds * 1.08)
        _milestones(ax, milestones)
    axes[0].set_ylabel("seconds alive")
    axes[0].text(
        series.last,
        series.cap_seconds,
        f"round cap, {series.cap_seconds:g} s ",
        color=INK_2,
        fontsize=11,
        ha="right",
        va="bottom",
    )
    last = axes[-1]
    _direct_labels(
        last,
        series.last,
        [trend(getattr(series.species[-1], field))[-1] for _, field in stats],
        [label for label, _ in stats],
        series.cap_seconds * 1.08,
    )
    return figure


DEATH_BANDS = ("alive at the end", "caught by a fox", "starved")
"""The deaths chart's series, in slot order."""
STACK_ORDER = ("caught by a fox", "starved", "alive at the end")
"""The deaths chart's bands, bottom to top."""


def death_bands(species: SpeciesSeries) -> dict[str, np.ndarray]:
    """The trend of each band of the deaths chart, in critters."""
    return {
        "alive at the end": trend(species.alive),
        "caught by a fox": trend(species.caught),
        "starved": trend(species.starved),
    }


def deaths_figure(series: RunSeries, milestones: Sequence[int]) -> Figure:
    """One panel per species: how its critters ended each round, stacked to `per_species`."""
    colors = dict(zip(DEATH_BANDS, SLOTS, strict=True))
    figure, axes = _panels(
        series,
        "How each generation's critters ended their round",
        f"Out of {series.per_species} critters per species  ·  "
        f"average over {TREND_GENERATIONS} generations  ·  {MILESTONE_NOTE}",
        DEATH_BANDS,
        patches=True,
    )
    for ax, species in zip(axes, series.species, strict=True):
        bands = death_bands(species)
        ax.stackplot(
            series.generations,
            *(bands[band] for band in STACK_ORDER),
            colors=[colors[band] for band in STACK_ORDER],
            alpha=BAND_ALPHA,
            edgecolor=SURFACE,
            linewidth=1.0,
        )
        ax.set_ylim(0, series.per_species)
        ax.grid(False)
        _milestones(ax, milestones, on_fill=True)
    axes[0].set_ylabel(f"critters (of {series.per_species})")
    bottom = 0.0
    bands = death_bands(series.species[-1])
    for band in STACK_ORDER:
        height = float(bands[band][-1])
        if height >= BAND_LABEL_MIN:
            axes[-1].text(
                series.last - 4,
                bottom + height / 2,
                band.split(" ")[0],
                color=ON_FILL,
                fontsize=12,
                ha="right",
                va="center",
            )
        bottom += height
    return figure


def apples_figure(series: RunSeries, milestones: Sequence[int]) -> Figure:
    """The apples eaten per critter, one line per species on one panel."""
    names = [s.name for s in series.species]
    figure = Figure(figsize=FIG_SIZE, dpi=DPI)
    _titles(
        figure,
        "Apples eaten per critter",
        f"faint: each generation  ·  solid: average over {TREND_GENERATIONS} generations  ·  "
        f"{MILESTONE_NOTE}",
    )
    _legend(figure, names)
    ax = figure.subplots()
    figure.subplots_adjust(left=0.07, right=0.9, top=AXES_TOP, bottom=0.11)
    top = 0.0
    for color, species in zip(SLOTS, series.species, strict=True):
        _raw_and_trend(ax, series.generations, species.apples, color)
        top = max(top, float(species.apples.max()))
    ax.set_ylim(0, top * 1.08)
    ax.set_xlim(-3, series.last + 3)
    ax.set_xlabel("generation")
    ax.set_ylabel("apples eaten per critter")
    _milestones(ax, milestones)
    _direct_labels(
        ax, series.last, [trend(s.apples)[-1] for s in series.species], names, top * 1.08
    )
    return figure


def _titles(figure: Figure, title: str, subtitle: str) -> None:
    figure.text(TITLE_X, 0.935, title, fontsize=20, color=INK, ha="left", va="baseline")
    figure.text(TITLE_X, 0.885, subtitle, fontsize=12, color=INK_2, ha="left", va="baseline")


def _legend(figure: Figure, labels: Sequence[str], patches: bool = False) -> None:
    """One legend for the whole chart, in a row under the subtitle, in series order."""
    from matplotlib.patches import Patch

    if patches:
        handles = [
            Patch(color=c, alpha=BAND_ALPHA, label=label)
            for c, label in zip(SLOTS, labels, strict=False)
        ]
    else:
        handles = [
            Line2D([], [], color=c, linewidth=TREND_WIDTH, label=label)
            for c, label in zip(SLOTS, labels, strict=False)
        ]
    figure.legend(
        handles=handles,
        loc="upper left",
        bbox_to_anchor=(TITLE_X - 0.008, LEGEND_TOP),
        ncol=len(handles),
        labelcolor=INK_2,
        handlelength=1.6,
        columnspacing=1.4,
    )


def _panels(
    series: RunSeries, title: str, subtitle: str, labels: Sequence[str], patches: bool = False
):
    """A figure with one panel per species, sharing the y axis, titled and with a legend."""
    figure = Figure(figsize=FIG_SIZE, dpi=DPI)
    _titles(figure, title, subtitle)
    _legend(figure, labels, patches)
    axes = figure.subplots(1, len(series.species), sharey=True)
    figure.subplots_adjust(left=0.065, right=0.93, top=AXES_TOP, bottom=0.11, wspace=0.1)
    for ax, species in zip(axes, series.species, strict=True):
        ax.set_title(species.name, pad=22)
        ax.set_xlim(-3, series.last + 3)
        ax.set_xlabel("generation")
    return figure, list(axes)


def _raw_and_trend(ax, generations: np.ndarray, values: np.ndarray, color: str) -> None:
    ax.plot(generations, values, color=color, linewidth=RAW_WIDTH, alpha=RAW_ALPHA)
    ax.plot(generations, trend(values), color=color, linewidth=TREND_WIDTH)


def _milestones(ax, milestones: Sequence[int], on_fill: bool = False) -> None:
    """A thin dotted line at each milestone generation, numbered just above the panel. Close
    milestones, such as 0 and 10, have their numbers nudged apart."""
    left, right = ax.get_xlim()
    placed: list[float] = []
    for generation in sorted(set(milestones)):
        line = ax.axvline(
            generation,
            color=SURFACE if on_fill else AXIS,
            linewidth=1.0,
            linestyle=(0, (1, 2.5)),
            zorder=3,
        )
        line.set_gid("milestone")
        x = (generation - left) / (right - left)
        if placed and x - placed[-1] < MILESTONE_GAP:
            x = placed[-1] + MILESTONE_GAP
        placed.append(x)
        ax.text(
            x,
            1.012,
            str(generation),
            transform=ax.transAxes,
            color=INK_2,
            fontsize=10,
            ha="center",
            va="bottom",
        )


def _direct_labels(
    ax, x: float, ys: Sequence[float], labels: Sequence[str], y_range: float
) -> None:
    """Name each line at its right end, pushed apart where lines end close together."""
    gap = LABEL_GAP * y_range
    order = np.argsort(ys)
    placed: list[float] = []
    for i in order:
        y = float(ys[i])
        if placed and y - placed[-1] < gap:
            y = placed[-1] + gap
        placed.append(y)
        ax.text(x + 6, y, labels[i], color=INK_2, fontsize=12, ha="left", va="center")
