"""Charts of a run (spec `metric-charts`): the series, the figures and `farm plot`."""

import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest


def test_other_commands_do_not_import_matplotlib():
    code = "import sys, farm.cli, farm.app, farm.record; print('matplotlib' in sys.modules)"
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert result.stdout.strip() == "False"


# --- 5.2 the series ---

REFERENCE = Path(__file__).resolve().parents[1] / "reference"


@pytest.fixture(scope="module")
def series():
    from farm.charts import load_series
    from farm.runs import load_run

    return load_series(load_run(REFERENCE))


def test_fitness_in_seconds(series):
    bird = series.species[0]
    assert [s.name for s in series.species] == ["bird", "rabbit", "mouse"]
    assert bird.best[0] == pytest.approx(1349 / 30)
    assert bird.mean[0] == pytest.approx(640.225 / 30)
    assert series.cap_seconds == 180
    assert series.last == 299 and len(series.generations) == 300


def test_every_critter_ends_somehow(series):
    for s in series.species:
        assert np.array_equal(s.alive + s.caught + s.starved, np.full(300, 40.0))
        assert (s.alive >= 0).all()


def test_the_trend_is_the_levels_average(series):
    from farm.charts import TREND_GENERATIONS, trend
    from farm.levels import smooth

    assert TREND_GENERATIONS == 9
    mean = series.species[1].mean
    assert np.array_equal(trend(mean), smooth(mean))


def test_milestones_of_the_charts(series):
    from farm.charts import ChartError, resolve_milestones

    assert resolve_milestones(series, [0, 10, 50, "last"]) == [0, 10, 50, 299]
    with pytest.raises(ChartError, match="generation 300 is past"):
        resolve_milestones(series, [0, 300])


# --- 5.3 the figures ---


@pytest.fixture(scope="module")
def reference_charts(tmp_path_factory):
    from farm.charts import write_charts
    from farm.runs import load_run

    out = tmp_path_factory.mktemp("charts")
    return out, write_charts(load_run(REFERENCE), out)


def test_charts_of_the_reference_run(reference_charts):
    import xml.etree.ElementTree as ET

    from PIL import Image

    out, written = reference_charts
    names = sorted(p.name for p in out.iterdir())
    assert names == [f"{c}.{k}" for c in ("apples", "deaths", "fitness") for k in ("png", "svg")]
    assert sorted(written) == sorted(out.iterdir())
    for path in out.glob("*.png"):
        with Image.open(path) as image:
            assert image.size == (1920, 1080)
    for path in out.glob("*.svg"):
        assert ET.parse(path).getroot().tag.endswith("svg")


def test_plotting_again(reference_charts, tmp_path):
    from farm.charts import write_charts
    from farm.runs import load_run

    out, _ = reference_charts
    write_charts(load_run(REFERENCE), tmp_path)
    for path in out.iterdir():
        assert (tmp_path / path.name).read_bytes() == path.read_bytes(), path.name


def test_the_committed_charts_are_current(reference_charts):
    """`presentation/assets/charts/` holds what `farm plot --run reference` writes; if this
    fails after a change to the charts or the reference run, plot again and commit."""
    out, _ = reference_charts
    committed = REFERENCE.parent / "presentation" / "assets" / "charts"
    assert sorted(p.name for p in committed.iterdir()) == sorted(p.name for p in out.iterdir())
    for path in out.iterdir():
        assert (committed / path.name).read_bytes() == path.read_bytes(), path.name


def _figures(series):
    import matplotlib

    from farm.charts import STYLE, apples_figure, deaths_figure, fitness_figure

    marks = [0, 10, 50, 299]
    with matplotlib.rc_context(STYLE):
        return {
            "fitness": fitness_figure(series, marks),
            "deaths": deaths_figure(series, marks),
            "apples": apples_figure(series, marks),
        }


def test_panels_legends_and_milestones(series):
    figures = _figures(series)
    legends = {
        "fitness": ["mean", "median", "best"],
        "deaths": ["alive at the end", "caught by a fox", "starved"],
        "apples": ["bird", "rabbit", "mouse"],
    }
    for name, figure in figures.items():
        assert len(figure.axes) == (1 if name == "apples" else 3), name
        (legend,) = figure.legends
        assert [t.get_text() for t in legend.get_texts()] == legends[name]
        for ax in figure.axes:
            lines = [line for line in ax.get_lines() if line.get_gid() == "milestone"]
            assert [line.get_xdata()[0] for line in lines] == [0, 10, 50, 299], name


def test_everything_drawn_fits_in_the_figure(series):
    from matplotlib.backends.backend_agg import FigureCanvasAgg

    for name, figure in _figures(series).items():
        canvas = FigureCanvasAgg(figure)
        canvas.draw()
        drawn = figure.get_tightbbox(canvas.get_renderer())  # in inches
        width, height = figure.get_size_inches()
        assert drawn.x0 >= 0 and drawn.y0 >= 0, name
        assert drawn.x1 <= width and drawn.y1 <= height, name


# --- 5.4 farm plot ---

FARM = Path(sys.executable).parent / "farm"
CHART_FILES = sorted(f"{c}.{k}" for c in ("fitness", "deaths", "apples") for k in ("svg", "png"))


def run_plot(*args: str):
    return subprocess.run(
        [FARM, "plot", *args],
        capture_output=True,
        text=True,
        timeout=120,
        cwd=REFERENCE.parent,
    )


def test_plot_the_reference_run(reference_charts, tmp_path):
    out = tmp_path / "charts"
    result = run_plot("--run", "reference", "--out-dir", str(out))
    assert result.returncode == 0, result.stderr
    assert sorted(p.name for p in out.iterdir()) == CHART_FILES
    assert result.stdout.count("wrote ") == 6
    made, _ = reference_charts  # the default milestones are 0, 10, 50 and last
    for name in CHART_FILES:
        assert (out / name).read_bytes() == (made / name).read_bytes(), name


def test_plot_not_a_run(tmp_path):
    out = tmp_path / "charts"
    result = run_plot("--run", "docs", "--out-dir", str(out))
    assert result.returncode == 1
    assert "not a run directory" in result.stderr and "docs" in result.stderr
    assert not out.exists()


def test_plot_a_milestone_past_the_run(tmp_path):
    out = tmp_path / "charts"
    result = run_plot("--run", "reference", "--out-dir", str(out), "--milestones", "0,300")
    assert result.returncode == 1
    assert "generation 300 is past the run's last generation, 299" in result.stderr
    assert not out.exists()


def test_plot_a_run_without_metrics(tmp_path):
    run = tmp_path / "run"
    run.mkdir()
    shutil.copy(REFERENCE / "config.json", run)
    result = run_plot("--run", str(run), "--out-dir", str(tmp_path / "charts"))
    assert result.returncode == 1
    assert "has no metrics.csv" in result.stderr
