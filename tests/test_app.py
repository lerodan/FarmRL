import json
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

from farm.app import (
    SCREEN_RESERVE,
    Playback,
    advance,
    fit_scale,
    handle_events,
    overlay,
    window_layout,
)
from farm.config import FarmConfig
from farm.runs import LEVELS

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


# --- S7: the window with the brain view's side panel ---

FRAME = (2150, 1200)


def test_wide_desktop_gets_the_side_panel():
    layout = window_layout((5120, 1440), FRAME, None, brain=True)
    assert layout.panel and layout.scale == 1.0
    assert layout.size == (2910, 1200)


def test_laptop_desktop_has_no_room_for_the_panel():
    with_brain = window_layout((1512, 982), FRAME, None, brain=True)
    without = window_layout((1512, 982), FRAME, None, brain=False)
    assert not with_brain.panel
    assert with_brain.size == without.size
    assert with_brain.scale == fit_scale(1512, 982, *FRAME)


def test_explicit_scale_with_the_panel():
    layout = window_layout((5120, 1440), FRAME, 0.5, brain=True)
    assert layout.panel and layout.size == (1455, 600)


def test_explicit_scale_too_wide_for_the_panel():
    layout = window_layout((1512, 982), FRAME, 0.6, brain=True)
    assert not layout.panel and layout.size == (1290, 720)


@pytest.mark.parametrize("desktop", [(5120, 1440), (1512, 982), (1024, 768), (10000, 10000)])
@pytest.mark.parametrize("scale", [None, 0.5])
def test_without_the_brain_view_the_window_is_as_before(desktop, scale):
    layout = window_layout(desktop, FRAME, scale, brain=False)
    expected = fit_scale(*desktop, *FRAME) if scale is None else scale
    assert not layout.panel
    assert layout.scale == expected
    assert layout.size == (round(2150 * expected), round(1200 * expected))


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
    for command in ("watch", "snapshot", "train", "levels", "eval", "record", "plot", "diagrams"):
        assert command in result.stdout


def test_watch_without_a_mode_is_a_usage_error():
    result = run_farm("watch")
    assert result.returncode != 0
    assert "--empty" in result.stderr
    assert "--random" in result.stderr
    assert "--run" in result.stderr


def test_watch_help_lists_the_keys():
    result = run_farm("watch", "--help")
    assert result.returncode == 0
    text = " ".join(result.stdout.split())
    keys = ("space pauses", "+ and - change the speed", "r restarts", "h highlights", "Esc")
    for key in (*keys, "b shows or hides the highlighted critter's brain view"):
        assert key in text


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


def post_key(pygame, key, unicode: str = "") -> None:
    pygame.event.post(
        pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode=unicode, scancode=0)
    )


def press(pygame, view, playback, *keys) -> bool:
    """Post the keys, then handle them; return whether quitting was asked."""
    pygame.event.clear()
    for key in keys:
        if isinstance(key, tuple):
            post_key(pygame, *key)
        else:
            post_key(pygame, key)
    return handle_events(pygame, view, playback)


def test_g_toggles_the_gauges(pygame_display):
    pygame = pygame_display
    view, playback = SimpleNamespace(show_gauges=True), Playback(3)

    assert press(pygame, view, playback, pygame.K_g) is False
    assert view.show_gauges is False

    assert press(pygame, view, playback, pygame.K_g) is False
    assert view.show_gauges is True


def test_esc_and_closing_quit(pygame_display):
    pygame = pygame_display
    pygame.event.clear()
    view, playback = SimpleNamespace(show_gauges=True), Playback(3)

    post_key(pygame, pygame.K_ESCAPE)
    assert handle_events(pygame, view, playback) is True

    pygame.event.post(pygame.event.Event(pygame.QUIT))
    assert handle_events(pygame, view, playback) is True
    assert handle_events(pygame, view, playback) is False  # nothing pending


# --- S5: playback keys ---


def test_pausing_and_resuming(pygame_display):
    pygame = pygame_display
    view, playback = SimpleNamespace(show_gauges=True), Playback(3)
    press(pygame, view, playback, pygame.K_SPACE)
    assert playback.paused
    press(pygame, view, playback, pygame.K_SPACE)
    assert not playback.paused


def test_faster(pygame_display):
    pygame = pygame_display
    view, playback = SimpleNamespace(show_gauges=True), Playback(3)
    assert playback.speed == 1 and playback.frame_plan(30) == (1, 30)
    press(pygame, view, playback, pygame.K_PLUS, pygame.K_EQUALS)
    assert playback.speed == 4
    assert playback.frame_plan(30) == (4, 30)


def test_speed_limits(pygame_display):
    pygame = pygame_display
    view, playback = SimpleNamespace(show_gauges=True), Playback(3)
    press(pygame, view, playback, pygame.K_MINUS, pygame.K_KP_MINUS, pygame.K_MINUS)
    assert playback.speed == 0.25
    assert playback.frame_plan(30) == (1, 7.5)
    press(pygame, view, playback, *[pygame.K_KP_PLUS] * 10)
    assert playback.speed == 8
    assert playback.frame_plan(30) == (8, 30)


def test_plus_by_its_character(pygame_display):
    # A layout where "+" comes from a key pygame does not name K_PLUS or K_EQUALS.
    pygame = pygame_display
    view, playback = SimpleNamespace(show_gauges=True), Playback(3)
    press(pygame, view, playback, (pygame.K_RIGHTBRACKET, "+"))
    assert playback.speed == 2
    press(pygame, view, playback, (pygame.K_SLASH, "-"))
    assert playback.speed == 1


def test_cycling_the_species(pygame_display):
    pygame = pygame_display
    view, playback = SimpleNamespace(show_gauges=True), Playback(3)
    seen = [playback.species]
    for _ in range(4):
        press(pygame, view, playback, pygame.K_h)
        seen.append(playback.species)
    assert seen == [0, 1, 2, None, 0]


def test_keys_work_while_paused(pygame_display):
    pygame = pygame_display
    view, playback = SimpleNamespace(show_gauges=True), Playback(3)
    press(pygame, view, playback, pygame.K_SPACE, pygame.K_g, pygame.K_h, pygame.K_r)
    assert playback.paused and not view.show_gauges
    assert playback.species == 1 and playback.restart


def test_no_species_to_highlight_on_the_empty_farm(pygame_display):
    pygame = pygame_display
    view, playback = SimpleNamespace(show_gauges=True), Playback(0)
    assert playback.species is None
    press(pygame, view, playback, pygame.K_h)
    assert playback.species is None


def test_brain_view_off_by_default(pygame_display):
    pygame = pygame_display
    view, playback = SimpleNamespace(show_gauges=True), Playback(3)
    assert playback.brain is False
    press(pygame, view, playback, pygame.K_b)
    assert playback.brain is True
    press(pygame, view, playback, pygame.K_b)
    assert playback.brain is False


def test_a_restart_keeps_the_brain_view(pygame_display):
    pygame = pygame_display
    view, playback = SimpleNamespace(show_gauges=True), Playback(3, brain=True)
    press(pygame, view, playback, pygame.K_r)
    assert playback.restart and playback.brain


def test_the_overlay_carries_the_brain_view_and_the_rank():
    from farm import replay

    r = replay.random_brains(FarmConfig(), 0)
    world = r.new_world()
    shown = overlay(r, world, Playback(3, brain=True))
    assert shown.brain and shown.highlight == 0
    assert np.array_equal(shown.rank, r.rank)
    assert overlay(r, world, Playback(3)).brain is False

    empty = replay.empty(FarmConfig(), 0)
    shown = overlay(empty, empty.new_world(), Playback(0, brain=True))
    assert shown.highlight is None and shown.rank is None


def critter_state(world) -> tuple:
    c = world.critters
    return (
        world.tick,
        c.pos.copy(),
        c.energy.copy(),
        c.alive.copy(),
        c.death_tick.copy(),
        world.foxes.pos.copy(),
        world.apple_pos[world.apple_active].copy(),
    )


def same_state(a: tuple, b: tuple) -> bool:
    return a[0] == b[0] and all(np.array_equal(x, y) for x, y in zip(a[1:], b[1:], strict=True))


def short_round():
    from farm import replay
    from farm.config import RoundConfig

    return replay.random_brains(FarmConfig(round=RoundConfig(max_ticks=403)), 5)


def test_same_round_at_every_speed():
    r = short_round()
    slow, fast = r.new_world(), r.new_world()
    while not fast.round_over:
        advance(fast, 8)
        while slow.tick < fast.tick:
            advance(slow, 1)
        assert same_state(critter_state(slow), critter_state(fast))
    assert slow.round_over and slow.end_tick == fast.end_tick == 403


def test_restarting_a_replay():
    r = short_round()
    first = r.new_world()
    states = []
    for _ in range(300):
        states.append(critter_state(first))
        advance(first, 1)
    advance(first, 1000)  # past the end of the round
    assert first.round_over
    again = r.new_world()
    for state in states:
        assert same_state(critter_state(again), state)
        advance(again, 1)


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
from farm import replay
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
keys = {int(k): getattr(pygame, name) for k, name in (a.split(":") for a in sys.argv[2:])}


def handle_events(pygame, renderer, playback):
    global frames
    frames += 1
    key = pygame.K_ESCAPE if frames == 10 else keys.get(frames)
    if key is not None:
        pygame.event.post(
            pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode="", scancode=0)
        )
    return real_handle_events(pygame, renderer, playback)


app.handle_events = handle_events
critters = CritterConfig(per_species=int(sys.argv[1]))
config = FarmConfig(critters=critters, round=RoundConfig(max_ticks=3))
app.watch(replay.random_brains(config, 0), scale=0.25)
print(frames, steps)
"""


@pytest.mark.parametrize(
    ("per_species", "keys", "expected"),
    [
        ("40", [], "10 [1, 2, 3]"),  # ends at the cap at tick 3
        ("2", [], "10 []"),  # over at tick 0
        ("40", ["5:K_r"], "10 [1, 2, 3, 1, 2, 3]"),  # r after the end plays the round again
        ("40", ["1:K_SPACE"], "10 []"),  # paused from the first frame
        ("40", ["1:K_SPACE", "4:K_SPACE"], "10 [1, 2, 3]"),  # paused, then resumed
        ("40", ["1:K_PLUS"], "10 [1, 2, 3]"),  # x2: two ticks per frame, still stops at 3
    ],
)
def test_watch_stops_at_the_end_of_the_round(per_species, keys, expected):
    result = subprocess.run(
        [sys.executable, "-c", WATCH_SCRIPT, per_species, *keys],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    # The window kept drawing frames after the end, never stepped again, and quit on Esc.
    assert result.stdout.strip() == expected


WATCH_BRAIN_SCRIPT = """
import json
import os
import sys

os.environ["SDL_VIDEODRIVER"] = "dummy"
import pygame

import farm.app as app
from farm import replay
from farm.config import FarmConfig

scale = None if sys.argv[1] == "fit" else float(sys.argv[1])
brain = sys.argv[2] == "brain"
keys = {int(k): getattr(pygame, name) for k, name in (a.split(":") for a in sys.argv[3:])}
frames, seen = 0, []
real_handle_events = app.handle_events


def handle_events(pygame, renderer, playback):
    global frames
    frames += 1
    if frames > 1:  # what the previous frame showed
        seen.append(
            [
                list(pygame.display.get_surface().get_size()),
                renderer.panel_note,
                None if renderer.brain_drawing is None else renderer.brain_drawing.header,
                list(renderer.brain_drawing.layout.rect.size) if renderer.brain_drawing else None,
            ]
        )
    key = pygame.K_ESCAPE if frames == 6 else keys.get(frames)
    if key is not None:
        pygame.event.post(
            pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode="", scancode=0)
        )
    return real_handle_events(pygame, renderer, playback)


app.handle_events = handle_events
app.watch(replay.random_brains(FarmConfig(), 0), scale=scale, brain=brain)
print(json.dumps(seen))
"""


def watch_frames(scale: str, brain: bool, *keys: str) -> list:
    args = [scale, "brain" if brain else "plain", *keys]
    result = subprocess.run(
        [sys.executable, "-c", WATCH_BRAIN_SCRIPT, *args],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout.strip().splitlines()[-1])


def test_hiding_the_panels_contents():
    # The dummy desktop is 1024 x 768: at scale 0.25 the frame and the panel fit.
    seen = watch_frames("0.25", True, "2:K_b", "4:K_b")
    assert [size for size, *_ in seen] == [[728, 300]] * 5
    shown = [None, "bird · rank 1", [760, 1200]]
    hidden = ["brain view hidden (b)", None, None]
    assert [rest for _, *rest in seen] == [shown, hidden, hidden, shown, shown]


def test_the_panel_says_when_no_critter_is_highlighted_in_the_window():
    seen = watch_frames("0.25", True, "2:K_h", "3:K_h", "4:K_h")
    notes = [note for _, note, *_ in seen]
    headers = [header for _, _, header, _ in seen]
    assert headers[:3] == ["bird · rank 1", "rabbit · rank 1", "mouse · rank 1"]
    assert notes[3] == "no critter highlighted (h)"


def test_corner_overlay_without_room_for_the_panel():
    # Fitted to the dummy desktop, the frame leaves no room for the panel.
    seen = watch_frames("fit", True, "3:K_b")
    assert {tuple(size) for size, *_ in seen} == {(1010, 564)}
    corner = [None, "bird · rank 1", [640, 400]]
    assert [rest for _, *rest in seen] == [corner, corner, [None, None, None]] + [
        [None, None, None]
    ] * 2


def test_b_shows_the_corner_overlay_when_started_without_the_brain_view():
    seen = watch_frames("0.25", False, "2:K_b")
    assert {tuple(size) for size, *_ in seen} == {(538, 300)}
    assert seen[0][2] is None
    assert seen[1][2:] == ["bird · rank 1", [640, 400]]


def test_snapshot_past_the_end_of_the_round(tmp_path, pygame_display):
    from farm.sim.critters import random_population
    from farm.sim.round import play_round

    config = FarmConfig()
    end_tick = play_round(config, seed=0, genomes=random_population(config, 0)).end_tick
    late, last = tmp_path / "late.png", tmp_path / "last.png"
    for out, ticks in ((late, 6000), (last, end_tick)):
        result = run_farm("snapshot", "--random", "--ticks", str(ticks), "--out", str(out))
        assert result.returncode == 0, result.stderr

    assert png_size(late) == (2150, 1200)
    images = [pixels(pygame_display.image.load(out)) for out in (late, last)]
    assert np.array_equal(images[0], images[1])


def test_snapshot_until_all_dead(tmp_path, pygame_display):
    from farm import replay
    from farm.sim.critters import random_population
    from farm.sim.round import play_round

    config = FarmConfig()
    normal_end = play_round(config, seed=0, genomes=random_population(config, 0)).end_tick
    world = replay.until_all_dead(replay.random_brains(config, 0)).new_world()
    while not world.round_over:
        world.step()
    assert world.end_tick > normal_end
    late, last = tmp_path / "late.png", tmp_path / "last.png"
    for out, ticks in ((late, 100_000), (last, world.end_tick)):
        args = ("snapshot", "--random", "--until-all-dead", "--ticks", str(ticks))
        result = run_farm(*args, "--out", str(out))
        assert result.returncode == 0, result.stderr
    images = [pixels(pygame_display.image.load(out)) for out in (late, last)]
    assert np.array_equal(images[0], images[1])


@pytest.mark.parametrize("command", ["watch", "snapshot"])
def test_until_all_dead_needs_critters(command, tmp_path):
    extra = ("--out", str(tmp_path / "frame.png")) if command == "snapshot" else ()
    result = run_farm(command, "--empty", "--until-all-dead", *extra)
    assert result.returncode == 2
    assert "--until-all-dead" in result.stderr


# --- S7: --brain ---

REFERENCE = Path(__file__).resolve().parents[1] / "reference"


def test_snapshot_of_a_replay_with_its_brain(tmp_path, pygame_display):
    from farm.render.frame import brain_overlay_rect

    images = {}
    for name, extra in (("with", ("--brain",)), ("without", ())):
        out = tmp_path / f"{name}.png"
        args = ("snapshot", "--run", str(REFERENCE), "--level", "best", "--ticks", "300")
        result = run_farm(*args, *extra, "--out", str(out), dummy=False)
        assert result.returncode == 0, result.stderr
        assert png_size(out) == (2150, 1200)
        images[name] = pixels(pygame_display.image.load(out))

    rect = brain_overlay_rect((2150, 1200))
    inside = np.zeros((2150, 1200), dtype=bool)
    inside[rect.left : rect.right, rect.top : rect.bottom] = True
    assert np.array_equal(images["with"][~inside], images["without"][~inside])
    assert not np.array_equal(images["with"][inside], images["without"][inside])


def test_snapshot_of_random_brains_with_the_brain_view(tmp_path, pygame_display):
    out = tmp_path / "frame.png"
    result = run_farm("snapshot", "--random", "--brain", "--ticks", "30", "--out", str(out))
    assert result.returncode == 0, result.stderr
    assert png_size(out) == (2150, 1200)


@pytest.mark.parametrize("command", ["watch", "snapshot"])
def test_brain_view_needs_critters(command, tmp_path):
    extra = ("--out", str(tmp_path / "frame.png")) if command == "snapshot" else ()
    result = run_farm(command, "--empty", "--brain", *extra)
    assert result.returncode == 2
    assert "--brain" in result.stderr
    assert not (tmp_path / "frame.png").exists()


# --- farm train ---


def test_training_a_few_generations(tmp_path):
    result = run_farm("train", "--generations", "2", "--name", "demo", "--runs-dir", str(tmp_path))
    assert result.returncode == 0, result.stderr

    lines = result.stdout.splitlines()
    (run_dir,) = tmp_path.iterdir()
    assert run_dir.name.endswith("_demo")
    assert lines[0] == f"run directory: {run_dir}"
    assert len([line for line in lines if line.startswith("gen ")]) == 6
    assert re.fullmatch(r"levels: dumb 0, medium [01], ok [01], good [01], best 1", lines[-2])
    assert lines[-1].startswith("2 generations, 2 rounds in ")
    assert lines[-1].endswith(" s per round")
    files = {"config.json", "metrics.csv", "best.npz", "generations", "levels"}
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
from pathlib import Path
from farm.cli import main

status = main(["train", "--generations", "1", "--runs-dir", sys.argv[1]])
(run_dir,) = Path(sys.argv[1]).iterdir()
levels_status = main(["levels", "--run", str(run_dir)])
eval_status = main(["eval", "--run", str(run_dir), "--seeds", "1"])
loaded = sorted(name for name in sys.modules if name.startswith(("pygame", "farm.render")))
assert not loaded, f"training, levels or eval loaded: {loaded}"
print("ok", status, levels_status, eval_status)
"""


def test_training_never_loads_pygame(tmp_path):
    result = subprocess.run(
        [sys.executable, "-c", TRAIN_WITHOUT_PYGAME, str(tmp_path)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[-1] == "ok 0 0 0"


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


# --- farm levels ---


def small_run(tmp_path, generations: int):
    from tests.test_runs import train_small

    run, _, _ = train_small(tmp_path, generations=generations)
    return run


def test_levels_for_a_run_trained_before_levels_existed(tmp_path):
    run = small_run(tmp_path, generations=3)
    shutil.rmtree(run.path / "levels")

    result = run_farm("levels", "--run", str(run.path))

    assert result.returncode == 0, result.stderr
    assert re.fullmatch(
        r"levels: dumb 0, medium [0-2], ok [0-2], good [0-2], best 2", result.stdout.strip()
    )
    assert sorted(p.name for p in (run.path / "levels").iterdir()) == [
        "1_dumb.npz",
        "2_medium.npz",
        "3_ok.npz",
        "4_good.npz",
        "5_best.npz",
    ]


def test_picking_the_levels_by_hand(tmp_path):
    run = small_run(tmp_path, generations=8)

    result = run_farm("levels", "--run", str(run.path), "--gens", "0,2,3,5,last")

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "levels: dumb 0, medium 2, ok 3, good 5, best 7"
    assert [run.level(name).generation for name in LEVELS] == [0, 2, 3, 5, 7]


def test_a_generation_that_is_not_saved(tmp_path):
    run = small_run(tmp_path, generations=3)
    before = {p.name: p.read_bytes() for p in (run.path / "levels").iterdir()}

    result = run_farm("levels", "--run", str(run.path), "--gens", "0,1,1,2,80")

    assert result.returncode == 1
    assert "generation 80" in result.stderr
    assert {p.name: p.read_bytes() for p in (run.path / "levels").iterdir()} == before


@pytest.mark.parametrize("gens", ["0,1,2", "0,1,x,2,3", "0,1,-2,2,3"])
def test_malformed_level_generations(tmp_path, gens):
    result = run_farm("levels", "--run", str(tmp_path), "--gens", gens)
    assert result.returncode == 2
    assert "--gens" in result.stderr


def test_levels_of_a_folder_that_is_not_a_run(tmp_path):
    result = run_farm("levels", "--run", str(tmp_path))
    assert result.returncode == 1
    assert "not a run directory" in result.stderr
    assert str(tmp_path) in result.stderr


# --- S6: farm train --set ---


def train_with(tmp_path, *overrides: str):
    args = [a for o in overrides for a in ("--set", o)]
    return run_farm("train", "--generations", "1", "--runs-dir", str(tmp_path), *args)


def test_overriding_two_parameters(tmp_path):
    from farm import replay
    from farm.runs import load_run

    result = train_with(tmp_path, "foxes.count=3", "critters.species.mouse.max_energy_s=20")

    assert result.returncode == 0, result.stderr
    (run_dir,) = tmp_path.iterdir()
    saved = json.loads((run_dir / "config.json").read_text())["config"]
    expected = FarmConfig().to_dict()
    expected["foxes"]["count"] = 3
    expected["critters"]["species"][2]["max_energy_s"] = 20.0
    assert saved == json.loads(json.dumps(expected))
    world = replay.generation(load_run(run_dir), 0).new_world()
    while world.tick < 150:  # the third and last fox comes in through the gate at tick 150
        world.step()
    assert world.foxes.count == 3


def test_overriding_the_fox_entry(tmp_path):
    result = train_with(tmp_path, "foxes.entry=corners")

    assert result.returncode == 0, result.stderr
    (run_dir,) = tmp_path.iterdir()
    saved = json.loads((run_dir / "config.json").read_text())["config"]
    assert saved["foxes"]["entry"] == "corners"


def test_the_same_parameter_twice(tmp_path):
    from farm.runs import load_run

    result = train_with(tmp_path, "foxes.count=3", "foxes.count=2")

    assert result.returncode == 0, result.stderr
    (run_dir,) = tmp_path.iterdir()
    assert load_run(run_dir).config.foxes.count == 2


@pytest.mark.parametrize(
    ("override", "named"),
    [
        ("foxes.colour=red", "foxes.colour"),
        ("foxes.count=2.5", "foxes.count"),
        ("foxes.count=-1", "foxes.count"),
        ("critters.species.cat.speed=5", "critters.species.cat"),
        ("evolution.parents=50", "evolution.parents"),
        ("foxes.count", "--set"),
        ("render.decoration_density=0.2", "render.decoration_density"),
    ],
)
def test_invalid_overrides(tmp_path, override, named):
    result = train_with(tmp_path / "runs", override)
    assert result.returncode == 2
    assert named in result.stderr
    assert "usage: farm train" in result.stderr
    assert not (tmp_path / "runs").exists()


# --- S6: farm eval ---


def test_evaluating_the_first_and_the_last_generation(tmp_path):
    run = small_run(tmp_path, generations=3)
    out = tmp_path / "eval.csv"

    result = run_farm("eval", "--run", str(run.path), "--seeds", "2", "--out", str(out))

    assert result.returncode == 0, result.stderr
    lines = result.stdout.splitlines()
    assert lines[0] == f"eval: {run.path}, 2 seeds"
    rows = [line.split() for line in lines if re.match(r"\s+\d+\s+(bird|rabbit|mouse)\s", line)]
    assert [(r[0], r[1]) for r in rows] == [
        (g, name) for g in ("0", "2") for name in ("bird", "rabbit", "mouse")
    ]
    assert lines[len(rows) + 2].startswith("improvement, gen 0 to 2")
    assert re.fullmatch(r"criterion S1: (met for every species|not met for .+)", lines[-2])
    assert lines[-1] == f"wrote {out}"
    assert len(out.read_text().splitlines()) == 7


def test_eval_of_a_generation_that_is_not_available(tmp_path):
    run = small_run(tmp_path, generations=3)

    result = run_farm("eval", "--run", str(run.path), "--gens", "0,80")

    assert result.returncode == 1
    assert "generation 80" in result.stderr and "available: 0 to 2" in result.stderr
    assert "eval:" not in result.stdout


def test_eval_with_no_seeds(tmp_path):
    result = run_farm("eval", "--run", str(tmp_path), "--seeds", "0")
    assert result.returncode == 2
    assert "--seeds" in result.stderr


def test_eval_of_a_folder_that_is_not_a_run(tmp_path):
    result = run_farm("eval", "--run", str(tmp_path))
    assert result.returncode == 1
    assert "not a run directory" in result.stderr


# --- S5: watching a run ---


@pytest.fixture(scope="module")
def ten_run(tmp_path_factory):
    from tests.test_replay import TEN, trained

    return trained(tmp_path_factory.mktemp("runs") / "ten", TEN, generations=3)


@pytest.mark.parametrize("command", [["watch"], ["snapshot", "--out", "x.png"]])
def test_run_without_a_generation(command, tmp_path):
    result = run_farm(*command, "--run", str(tmp_path))
    assert result.returncode == 2
    for option in ("--gen", "--level", "--best"):
        assert option in result.stderr


def test_generation_without_a_run():
    result = run_farm("watch", "--random", "--gen", "3")
    assert result.returncode == 2
    assert "--run" in result.stderr


def test_unknown_level(tmp_path):
    result = run_farm("watch", "--run", str(tmp_path), "--level", "great")
    assert result.returncode == 2
    for level in LEVELS:
        assert level in result.stderr


def test_watch_a_folder_that_is_not_a_run(tmp_path):
    folder = tmp_path / "some" / "folder"
    folder.mkdir(parents=True)
    result = run_farm("watch", "--run", str(folder), "--gen", "0", dummy=False)
    assert result.returncode == 1
    assert str(folder) in result.stderr
    assert "not a run directory" in result.stderr


def test_watch_a_generation_that_is_not_saved(ten_run):
    result = run_farm("watch", "--run", str(ten_run.path), "--gen", "80", dummy=False)
    assert result.returncode == 1
    assert "generation 80" in result.stderr
    assert "0 to 2" in result.stderr


def test_watch_levels_not_written(ten_run, tmp_path):
    copy = tmp_path / "copy"
    shutil.copytree(ten_run.path, copy)
    shutil.rmtree(copy / "levels")
    for option in (["--best"], ["--level", "ok"]):
        result = run_farm("watch", "--run", str(copy), *option, dummy=False)
        assert result.returncode == 1
        assert f"farm levels --run {copy}" in result.stderr


def test_snapshot_of_a_generation(ten_run, tmp_path, pygame_display):
    out = tmp_path / "frame.png"
    args = ("snapshot", "--run", str(ten_run.path), "--gen", "last", "--ticks", "300")
    result = run_farm(*args, "--out", str(out), dummy=False)
    assert result.returncode == 0, result.stderr
    assert png_size(out) == (2150, 1200)

    # The same frame as the replay drawn in this process, stars and highlight included.
    from farm import app, replay
    from farm.render.assets import load_assets
    from farm.render.frame import FrameRenderer

    r = replay.generation(ten_run, "last")
    world = r.new_world()
    app.advance(world, 300)
    renderer = FrameRenderer(r.config, world.layout, load_assets(r.config))
    expected = renderer.render(world, app.overlay(r, world, app.Playback(3)))
    assert np.array_equal(pixels(pygame_display.image.load(out)), pixels(expected))


@pytest.mark.parametrize("option", [["--level", "ok"], ["--best"], ["--gen", "1", "--seed", "4"]])
def test_snapshot_of_other_replays(ten_run, tmp_path, option):
    out = tmp_path / "frame.png"
    args = ("snapshot", "--run", str(ten_run.path), *option, "--ticks", "60", "--out", str(out))
    result = run_farm(*args)
    assert result.returncode == 0, result.stderr
    assert png_size(out) == (2150, 1200)
