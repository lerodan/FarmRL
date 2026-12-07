"""Videos (spec `video-recording`): the video frame, the ffmpeg writer, rounds, milestones
and the grid."""

import shutil

import numpy as np
import pytest

from farm import replay
from farm.config import FarmConfig, RoundConfig

SHORT = FarmConfig(round=RoundConfig(max_ticks=45))
"""Rounds that end at tick 45, so a whole video takes a second or two to record."""


def pixels(surface) -> np.ndarray:
    import pygame

    return pygame.surfarray.array3d(surface).astype(int)


@pytest.fixture(scope="module")
def short_replay():
    return replay.random_brains(SHORT, 4)


@pytest.fixture(scope="module")
def renderer(pygame_display, short_replay):
    from farm.render.assets import load_assets
    from farm.render.frame import FrameRenderer

    world = short_replay.new_world()
    return FrameRenderer(SHORT, world.layout, load_assets(SHORT))


def overlay_at_start(rep, world, brain: bool):
    from farm.app import Playback, overlay, species_count

    return overlay(rep, world, Playback(species_count(rep), brain=brain))


def scaled_field(renderer, world, rep) -> np.ndarray:
    import pygame

    from farm.record import FIELD_RECT

    field = renderer.render(world, overlay_at_start(rep, world, brain=False))
    return pixels(pygame.transform.smoothscale(field, FIELD_RECT.size))


# --- 2.2 the video frame ---


def test_the_field_in_a_frame(renderer, short_replay):
    from farm.record import FIELD_RECT, VIDEO_SIZE, compose_frame, new_canvas

    world = short_replay.new_world()
    for _ in range(20):
        world.step()
    frame = pixels(
        compose_frame(renderer, world, overlay_at_start(short_replay, world, False), new_canvas())
    )
    assert frame.shape[:2] == VIDEO_SIZE
    assert not frame[:, :4].any() and not frame[:, -4:].any()  # the black bars
    field = frame[:, FIELD_RECT.top : FIELD_RECT.bottom]
    assert np.array_equal(field, scaled_field(renderer, world, short_replay))


def test_brain_view_only_in_its_corner(renderer, short_replay):
    from farm.record import BRAIN_RECT, FIELD_RECT, compose_frame, new_canvas
    from farm.render.brain_view import BACKGROUND

    world = short_replay.new_world()
    with_brain = pixels(
        compose_frame(renderer, world, overlay_at_start(short_replay, world, True), new_canvas())
    )
    without = pixels(
        compose_frame(renderer, world, overlay_at_start(short_replay, world, False), new_canvas())
    )
    inside = np.zeros(with_brain.shape[:2], dtype=bool)
    inside[BRAIN_RECT.left : BRAIN_RECT.right, BRAIN_RECT.top : BRAIN_RECT.bottom] = True
    assert np.array_equal(with_brain[~inside], without[~inside])
    corner = with_brain[BRAIN_RECT.left + 2, BRAIN_RECT.top + 2]
    assert np.abs(corner - np.array(BACKGROUND)).max() <= 35  # nearly opaque, field faint
    # Without the brain view, the corner shows the scaled field.
    field = scaled_field(renderer, world, short_replay)
    rows = slice(BRAIN_RECT.top - FIELD_RECT.top, BRAIN_RECT.bottom - FIELD_RECT.top)
    corner_of_field = field[BRAIN_RECT.left : BRAIN_RECT.right, rows]
    assert np.array_equal(without[inside].reshape(corner_of_field.shape), corner_of_field)
    assert BRAIN_RECT.bottomright == (1908, 1064)


# --- 2.3 the ffmpeg writer ---

needs_ffmpeg = pytest.mark.skipif(
    shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
    reason="needs ffmpeg and ffprobe on the PATH",
)


def probe(path) -> list[dict]:
    """The streams of a video, as ffprobe reports them."""
    import json
    import subprocess

    out = subprocess.run(
        [
            *("ffprobe", "-v", "error", "-count_frames", "-of", "json"),
            *("-show_entries", "stream=codec_type,codec_name,width,height,r_frame_rate,pix_fmt"),
            *("-show_entries", "stream=nb_read_frames", str(path)),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(out.stdout)["streams"]


def gray_canvas(level: int):
    from farm.record import new_canvas

    canvas = new_canvas()
    canvas.fill((level, level, level))
    return canvas


@needs_ffmpeg
def test_format_of_a_recorded_video(pygame_display, tmp_path):
    from farm.record import VideoWriter

    out = tmp_path / "clip.mp4"
    with VideoWriter(out) as writer:
        for k in range(10):
            writer.write(gray_canvas(20 * k))
    assert writer.frames == 10
    (stream,) = probe(out)  # one stream: no audio
    assert stream["codec_type"] == "video" and stream["codec_name"] == "h264"
    assert (stream["width"], stream["height"]) == (1920, 1080)
    assert stream["r_frame_rate"] == "30/1"
    assert stream["pix_fmt"] == "yuv420p"
    assert int(stream["nb_read_frames"]) == 10
    assert not (tmp_path / "clip.mp4.partial").exists()


def test_no_ffmpeg(pygame_display, tmp_path, monkeypatch):
    from farm.record import FFMPEG_MISSING, RecordError, VideoWriter

    monkeypatch.setenv("PATH", "")
    out = tmp_path / "clip.mp4"
    with pytest.raises(RecordError, match="needs ffmpeg"), VideoWriter(out) as writer:
        writer.write(gray_canvas(0))
    assert "ffmpeg" in FFMPEG_MISSING
    assert list(tmp_path.iterdir()) == []


@needs_ffmpeg
def test_a_failing_ffmpeg(pygame_display, tmp_path):
    from farm.record import RecordError, VideoWriter

    out = tmp_path / "clip.mp4"
    (tmp_path / "clip.mp4.partial").mkdir()  # ffmpeg cannot open its output
    with (
        pytest.raises(RecordError, match="ffmpeg failed") as raised,
        VideoWriter(out) as writer,
    ):
        for _ in range(3):
            writer.write(gray_canvas(0))
    assert "clip.mp4.partial" in str(raised.value)  # ffmpeg's own message is quoted
    assert not out.exists()


@needs_ffmpeg
def test_interrupted_recording(pygame_display, tmp_path):
    from farm.record import VideoWriter

    out = tmp_path / "clip.mp4"
    with pytest.raises(KeyboardInterrupt), VideoWriter(out) as writer:
        for k in range(10):
            if k == 5:
                raise KeyboardInterrupt
            writer.write(gray_canvas(0))
    assert list(tmp_path.iterdir()) == []


# --- 2.4 a round on video ---


def decode(path, indices) -> list[np.ndarray]:
    """Frames `indices` of a video as RGB arrays shaped like `pixels`."""
    import subprocess

    chosen = "+".join(f"eq(n\\,{k})" for k in indices)
    raw = subprocess.run(
        [
            *("ffmpeg", "-v", "error", "-i", str(path), "-vf", f"select={chosen}"),
            *("-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"),
        ],
        capture_output=True,
        check=True,
    ).stdout
    frames = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 1080, 1920, 3)
    assert len(frames) == len(indices)
    return [frame.transpose(1, 0, 2).astype(int) for frame in frames]


def composed_frames(rep, renderer, keep=()):
    """(digest of every frame of the video of `rep`, {index: pixels} for the frames in
    `keep`), without holding every frame in memory."""
    import hashlib

    import pygame

    from farm.app import Playback, species_count
    from farm.record import video_frames

    world = rep.new_world()
    playback = Playback(species_count(rep), brain=True)
    digests, kept = [], {}
    for k, frame in enumerate(video_frames(rep, world, renderer, playback)):
        digests.append(hashlib.sha1(pygame.image.tobytes(frame, "RGB")).hexdigest())
        if k in keep:
            kept[k] = pixels(frame)
    return digests, kept


@needs_ffmpeg
def test_length_and_frames_of_a_video(pygame_display, tmp_path, short_replay, renderer):
    from farm.record import HOLD_FRAMES, record_video

    out = tmp_path / "round.mp4"
    lines = []
    recorded = record_video(short_replay, out, report=lines.append)
    end = recorded.end_tick
    assert end == 45  # the round's tick cap
    assert recorded.frames == end + 1 + HOLD_FRAMES == end + 91
    (stream,) = probe(out)
    assert int(stream["nb_read_frames"]) == end + 91
    assert lines == [f"wrote {out}: a round of 1.5 s, 136 frames"]

    indices = (0, end // 2, end, end + HOLD_FRAMES)
    digests, composed = composed_frames(short_replay, renderer, keep=indices)
    assert len(digests) == end + 91
    assert len(set(digests[end:])) == 1  # the last tick, held
    for k, frame in zip(indices, decode(out, indices), strict=True):
        assert np.abs(frame - composed[k]).mean() < 3, k


def test_same_frames_every_time(pygame_display, short_replay, renderer):
    first, _ = composed_frames(short_replay, renderer)
    second, _ = composed_frames(short_replay, renderer)
    assert len(first) == 45 + 91
    assert first == second


# --- 3.1 farm record ---


def record_cli(*args):
    from farm.cli import main

    return main(["record", *args])


@needs_ffmpeg
def test_recording_random_brains(pygame_display, tmp_path, monkeypatch, capsys):
    import farm.cli

    capped = FarmConfig(round=RoundConfig(max_ticks=30))
    monkeypatch.setattr(farm.cli, "FarmConfig", lambda: capped)
    out = tmp_path / "random.mp4"
    assert record_cli("--random", "--seed", "3", "--out", str(out)) == 0
    assert f"wrote {out}" in capsys.readouterr().out
    (stream,) = probe(out)
    assert int(stream["nb_read_frames"]) == 31 + 90

    from farm.render.assets import load_assets
    from farm.render.frame import FrameRenderer

    rep = replay.random_brains(capped, 3)
    renderer = FrameRenderer(capped, rep.new_world().layout, load_assets(capped))
    _, composed = composed_frames(rep, renderer, keep=(30,))
    (decoded,) = decode(out, (30,))
    assert np.abs(decoded - composed[30]).mean() < 3


@pytest.mark.parametrize(
    "args, message",
    [
        (("--empty", "--out", "x.mp4"), "--empty never ends"),
        (("--random",), "--out"),
        (("--run", "reference"), "--gen, --level, --best or --milestones"),
    ],
)
def test_record_usage_errors(tmp_path, monkeypatch, capsys, args, message):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as exited:
        record_cli(*args)
    assert exited.value.code == 2
    assert message in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


@needs_ffmpeg
def test_unknown_species(pygame_display, tmp_path, capsys):
    out = tmp_path / "x.mp4"
    with pytest.raises(SystemExit) as exited:
        record_cli("--random", "--highlight", "fox", "--out", str(out))
    assert exited.value.code == 2
    err = capsys.readouterr().err
    assert "unknown species 'fox'" in err and "bird, rabbit, mouse" in err
    assert list(tmp_path.iterdir()) == []


def test_record_without_ffmpeg(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("PATH", "")
    out = tmp_path / "x.mp4"
    assert record_cli("--random", "--out", str(out)) == 1
    assert "needs ffmpeg" in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


# --- 4.1 milestone videos ---


@pytest.fixture(scope="module")
def tiny_run(tmp_path_factory):
    """A run of 3 generations whose rounds end at tick 20, so their videos are short."""
    from farm.cli import main

    runs = tmp_path_factory.mktemp("runs")
    args = ["train", "--generations", "3", "--name", "tiny", "--runs-dir", str(runs)]
    assert main([*args, "--set", "round.max_ticks=20"]) == 0
    (run,) = runs.iterdir()
    return run


@needs_ffmpeg
def test_milestone_videos(pygame_display, tmp_path, tiny_run, capsys):
    out_dir = tmp_path / "videos"
    args = ("--run", str(tiny_run), "--milestones", "0,last", "--out-dir", str(out_dir))
    assert record_cli(*args) == 0
    assert sorted(p.name for p in out_dir.iterdir()) == ["gen_0000.mp4", "gen_0002.mp4"]
    out = capsys.readouterr().out
    assert "recording generation 0" in out and "recording generation 2" in out
    for name in ("gen_0000.mp4", "gen_0002.mp4"):
        (stream,) = probe(out_dir / name)
        assert int(stream["nb_read_frames"]) == 21 + 90


def test_default_milestones(monkeypatch):
    from farm.cli import build_parser

    args = build_parser().parse_args(["record", "--run", "reference", "--milestones"])
    assert args.milestones == [0, 10, 50, "last"]
    assert args.out_dir is None  # presentation/assets/videos when recording


@needs_ffmpeg
def test_a_milestone_that_is_not_available(tmp_path, capsys):
    from tests.test_reference import REFERENCE

    out_dir = tmp_path / "videos"
    args = ("--run", str(REFERENCE), "--milestones", "0,20", "--out-dir", str(out_dir))
    assert record_cli(*args) == 1
    assert "generation 20" in capsys.readouterr().err
    assert not out_dir.exists()


@pytest.mark.parametrize(
    "args, message",
    [
        (("--run", "reference", "--milestones", "--out", "x.mp4"), "use --out-dir"),
        (("--random", "--milestones"), "need --run"),
        (("--run", "reference", "--level", "best", "--out-dir", "v"), "--out-dir goes with"),
    ],
)
def test_milestone_usage_errors(tmp_path, monkeypatch, capsys, args, message):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as exited:
        record_cli(*args)
    assert exited.value.code == 2
    assert message in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


# --- 4.2 the grid ---

GRID_ENDS = (10, 30, 20, 15)
"""The tick each of the four test rounds ends at."""


@pytest.fixture(scope="module")
def grid_replays():
    return [
        replay.random_brains(FarmConfig(round=RoundConfig(max_ticks=end)), 4) for end in GRID_ENDS
    ]


GRID_LABELS = ("Generation 0", "Generation 10", "Generation 50", "Generation 299")


def grid_cell(frame: np.ndarray, k: int) -> np.ndarray:
    from farm.record import cell_rect

    cell = cell_rect(k)
    return frame[cell.left : cell.right, cell.top : cell.bottom]


BELOW_LABEL = 80
"""Rows of a cell below its label, where only the field is drawn."""


def test_the_grid(pygame_display, grid_replays):
    import pygame

    from farm.record import CELL_FIELD, HOLD_FRAMES, cell_rect, grid_frames, grid_renderer
    from farm.render.frame import Overlay

    assert [cell_rect(k).topleft for k in range(4)] == [(0, 0), (960, 0), (0, 540), (960, 540)]
    renderer = grid_renderer(grid_replays)
    assert not renderer.show_hud and not renderer.show_gauges
    checker = grid_renderer(grid_replays)  # draws the expected cells, apart from the grid
    worlds = [r.new_world() for r in grid_replays]
    frames = 0
    held = {}
    for tick, frame in enumerate(grid_frames(grid_replays, GRID_LABELS, renderer)):
        frames += 1
        if tick in (0, 12) or tick == max(GRID_ENDS) + HOLD_FRAMES:
            image = pixels(frame)
            for k, (rep, world) in enumerate(zip(grid_replays, worlds, strict=True)):
                while world.tick < min(tick, GRID_ENDS[k]):
                    world.step()
                cell = grid_cell(image, k)
                assert not cell[:, :2].any() and not cell[:, -2:].any()  # the black bars
                expected = pygame.transform.smoothscale(
                    checker.render(world, Overlay(elite=rep.elite)), CELL_FIELD.size
                )
                field = pixels(expected)[:, BELOW_LABEL - 2 :]
                assert np.array_equal(cell[:, BELOW_LABEL:-2], field), (tick, k)
        if tick >= GRID_ENDS[0]:  # the first round is over: its cell no longer changes
            cell = grid_cell(pixels(frame), 0)
            held.setdefault("first", cell)
            assert np.array_equal(cell, held["first"]), tick
    assert frames == max(GRID_ENDS) + 1 + HOLD_FRAMES


def test_a_round_ends_first(pygame_display, grid_replays):
    from farm.record import grid_label

    world = grid_replays[0].new_world()
    assert grid_label("Generation 0", world) == "Generation 0"
    while not world.round_over:
        world.step()
    assert grid_label("Generation 0", world) == "Generation 0 · round over at 0.3 s"


@needs_ffmpeg
def test_recording_a_grid(pygame_display, tmp_path, grid_replays):
    from farm.record import record_grid

    out = tmp_path / "grid.mp4"
    lines = []
    recorded = record_grid(grid_replays, GRID_LABELS, out, report=lines.append)
    assert recorded.end_tick == max(GRID_ENDS)
    (stream,) = probe(out)
    assert int(stream["nb_read_frames"]) == max(GRID_ENDS) + 91
    assert lines == [f"wrote {out}: four rounds, the longest of 1.0 s, 121 frames"]


# --- 4.3 --grid ---


@pytest.mark.parametrize(
    "args, message",
    [
        (("--run", "reference", "--milestones", "0,50,last", "--grid"), "needs 4 milestones"),
        (("--run", "reference", "--level", "best", "--grid", "--out", "x.mp4"), "--grid needs"),
    ],
)
def test_not_four_milestones(tmp_path, monkeypatch, capsys, args, message):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as exited:
        record_cli(*args)
    assert exited.value.code == 2
    assert message in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []
