import os
import re
import shutil
import signal
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from farm.app import SCREEN_RESERVE, fit_scale, handle_events
from farm.config import FarmConfig

FARM = str(Path(sys.executable).parent / "farm")


def run_farm(*args: str, env: dict | None = None, timeout: float = 60, dummy: bool = True):
    full_env = {k: v for k, v in os.environ.items() if k != "SDL_VIDEODRIVER"}
    if dummy:
        full_env["SDL_VIDEODRIVER"] = "dummy"
    full_env.update(env or {})
    return subprocess.run(
        [FARM, *args], capture_output=True, text=True, timeout=timeout, env=full_env
    )


# --- 5.1 window fitting ---


def test_large_desktop_shows_full_size():
    scale = fit_scale(5120, 1440, 2150, 1200)
    assert (round(2150 * scale), round(1200 * scale)) == (2150, 1200)


def test_laptop_desktop_fits_with_room_left():
    scale = fit_scale(1512, 982, 2150, 1200)
    w, h = round(2150 * scale), round(1200 * scale)
    assert w <= 1512
    assert h <= 982 * (1 - SCREEN_RESERVE)
    assert w / h == pytest.approx(2150 / 1200, abs=0.01)


def test_scale_never_exceeds_one():
    assert fit_scale(10000, 10000, 2150, 1200) == 1.0


# --- 5.2 snapshot ---


def test_writing_a_snapshot(tmp_path):
    out = tmp_path / "frame.png"
    # No dummy driver from the test: snapshot must avoid opening a window by itself.
    result = run_farm("snapshot", "--empty", "--ticks", "180", "--out", str(out), dummy=False)

    assert result.returncode == 0, result.stderr
    assert out.is_file()
    assert png_size(out) == (2150, 1200)


# --- 5.3 command line ---


def test_help_lists_the_subcommands():
    result = run_farm("--help")
    assert result.returncode == 0
    assert "watch" in result.stdout
    assert "snapshot" in result.stdout
    assert "train" in result.stdout


def test_watch_without_a_mode_is_a_usage_error():
    result = run_farm("watch")
    assert result.returncode != 0
    assert "--empty" in result.stderr
    assert "--random" in result.stderr


@pytest.mark.parametrize(
    ("command", "missing"),
    [
        (["watch", "--empty"], "apple.png"),
        (["snapshot", "--empty", "--out", "x"], "apple.png"),
        (["watch", "--random"], "mouse.png"),
        (["watch", "--random"], "fox.png"),
    ],
)
def test_missing_asset_is_named(tmp_path, command, missing):
    from farm.render.assets import assets_dir, required_files

    for filename in required_files(FarmConfig()):
        if filename != missing:
            shutil.copy(assets_dir() / filename, tmp_path / filename)

    result = run_farm(*command, env={"FARM_ASSETS_DIR": str(tmp_path)}, timeout=30)

    assert result.returncode != 0
    assert missing in result.stderr


# --- 5.1 random critters ---


def png_size(path: Path) -> tuple[int, int]:
    with path.open("rb") as file:
        header = file.read(24)
    assert header[:8] == b"\x89PNG\r\n\x1a\n"
    return int.from_bytes(header[16:20], "big"), int.from_bytes(header[20:24], "big")


def test_snapshot_with_critters(tmp_path):
    out = tmp_path / "frame.png"
    result = run_farm("snapshot", "--random", "--ticks", "90", "--out", str(out), dummy=False)

    assert result.returncode == 0, result.stderr
    assert png_size(out) == (2150, 1200)


def test_same_seed_same_critters(tmp_path, pygame_display):
    outs = [tmp_path / f"frame_{k}.png" for k in range(3)]
    for out, seed in zip(outs, ("4", "4", "5"), strict=True):
        args = ("snapshot", "--random", "--seed", seed, "--ticks", "60", "--out", str(out))
        result = run_farm(*args)
        assert result.returncode == 0, result.stderr

    images = [pixels(pygame_display.image.load(out)) for out in outs]
    assert np.array_equal(images[0], images[1])
    assert not np.array_equal(images[0], images[2])


# --- 5.2 keys in the watch window ---


def post_key(pygame, key) -> None:
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode="", scancode=0))


def test_g_toggles_the_gauges(pygame_display):
    pygame = pygame_display
    pygame.event.clear()
    view = SimpleNamespace(show_gauges=True)

    post_key(pygame, pygame.K_g)
    assert handle_events(pygame, view) is False
    assert view.show_gauges is False

    post_key(pygame, pygame.K_g)
    assert handle_events(pygame, view) is False
    assert view.show_gauges is True


def test_esc_and_closing_quit(pygame_display):
    pygame = pygame_display
    pygame.event.clear()
    view = SimpleNamespace(show_gauges=True)

    post_key(pygame, pygame.K_ESCAPE)
    assert handle_events(pygame, view) is True

    pygame.event.post(pygame.event.Event(pygame.QUIT))
    assert handle_events(pygame, view) is True
    assert handle_events(pygame, view) is False  # nothing pending


def pixels(surface) -> np.ndarray:
    import pygame

    return pygame.surfarray.array3d(surface).copy()


# --- 6.1 the end of the round ---

WATCH_SCRIPT = """
import os
import sys

os.environ["SDL_VIDEODRIVER"] = "dummy"
import pygame

import farm.app as app
from farm.config import CritterConfig, FarmConfig, RoundConfig
from farm.sim.world import World

steps = []
original_step = World.step


def step(world):
    original_step(world)
    steps.append(world.tick)


World.step = step

frames = 0
real_handle_events = app.handle_events


def handle_events(pygame, renderer):
    global frames
    frames += 1
    if frames == 10:
        pygame.event.post(
            pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0, unicode="", scancode=0)
        )
    return real_handle_events(pygame, renderer)


app.handle_events = handle_events
critters = CritterConfig(per_species=int(sys.argv[1]))
config = FarmConfig(critters=critters, round=RoundConfig(max_ticks=3))
app.watch(config, "random", seed=0, scale=0.25)
print(frames, steps)
"""


@pytest.mark.parametrize(
    ("per_species", "expected"),
    [("40", "10 [1, 2, 3]"), ("2", "10 []")],  # ends at the cap at tick 3; over at tick 0
)
def test_watch_stops_at_the_end_of_the_round(per_species, expected):
    result = subprocess.run(
        [sys.executable, "-c", WATCH_SCRIPT, per_species],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    # The window kept drawing frames after the end, never stepped again, and quit on Esc.
    assert result.stdout.strip() == expected


def test_snapshot_past_the_end_of_the_round(tmp_path, pygame_display):
    from farm.sim.critters import random_population
    from farm.sim.round import play_round

    config = FarmConfig()
    end_tick = play_round(config, seed=0, genomes=random_population(config, 0)).end_tick
    late, last = tmp_path / "late.png", tmp_path / "last.png"
    for out, ticks in ((late, 5000), (last, end_tick)):
        result = run_farm("snapshot", "--random", "--ticks", str(ticks), "--out", str(out))
        assert result.returncode == 0, result.stderr

    assert png_size(late) == (2150, 1200)
    images = [pixels(pygame_display.image.load(out)) for out in (late, last)]
    assert np.array_equal(images[0], images[1])


# --- farm train ---


def test_training_a_few_generations(tmp_path):
    result = run_farm("train", "--generations", "2", "--name", "demo", "--runs-dir", str(tmp_path))
    assert result.returncode == 0, result.stderr

    lines = result.stdout.splitlines()
    (run_dir,) = tmp_path.iterdir()
    assert run_dir.name.endswith("_demo")
    assert lines[0] == f"run directory: {run_dir}"
    assert len([line for line in lines if line.startswith("gen ")]) == 6
    assert lines[-1].startswith("2 generations, 2 rounds in ")
    assert lines[-1].endswith(" s per round")
    files = {"config.json", "metrics.csv", "best.npz", "generations"}
    assert files == {p.name for p in run_dir.iterdir()}
    assert sorted(p.name for p in (run_dir / "generations").iterdir()) == [
        "gen_0000.npz",
        "gen_0001.npz",
    ]


def test_invalid_generation_count():
    result = run_farm("train", "--generations", "0")
    assert result.returncode == 2
    assert "--generations" in result.stderr


def test_invalid_run_name(tmp_path):
    result = run_farm("train", "--generations", "1", "--name", "../x", "--runs-dir", str(tmp_path))
    assert result.returncode == 2
    assert "--name" in result.stderr
    assert not any(tmp_path.iterdir())


TRAIN_WITHOUT_PYGAME = """
import sys
from farm.cli import main

status = main(["train", "--generations", "1", "--runs-dir", sys.argv[1]])
loaded = sorted(name for name in sys.modules if name.startswith(("pygame", "farm.render")))
assert not loaded, f"training loaded: {loaded}"
print("ok", status)
"""


def test_training_never_loads_pygame(tmp_path):
    result = subprocess.run(
        [sys.executable, "-c", TRAIN_WITHOUT_PYGAME, str(tmp_path)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[-1] == "ok 0"


def test_ctrl_c_keeps_the_finished_generations(tmp_path):
    process = subprocess.Popen(
        [FARM, "train", "--generations", "100", "--runs-dir", str(tmp_path)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        for line in process.stdout:
            if line.startswith("gen    1  mouse"):
                break
        process.send_signal(signal.SIGINT)
        out, err = process.communicate(timeout=60)
    finally:
        process.kill()
    assert process.returncode == 130, err
    (run_dir,) = tmp_path.iterdir()
    assert re.search(
        rf"stopped: ([23]) generations finished, saved in {re.escape(str(run_dir))}", out
    )
    saved = sorted(p.name for p in (run_dir / "generations").iterdir())
    finished = int(re.search(r"stopped: (\d+)", out).group(1))
    assert saved == [f"gen_{g:04d}.npz" for g in range(finished)]
