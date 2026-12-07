"""Videos of the farm for the slides: rounds rendered off-screen and piped to ffmpeg.

A video frame is 1920 × 1080: the 2150 × 1200 field as the watch window draws it, scaled to
the full width (1920 × 1072) between black bars 4 pixels tall, and the highlighted critter's
brain view drawn over the field's bottom-right corner at the video's own resolution, so its
labels stay sharp. A video holds one frame per tick, from tick 0 to the end of the round, then
holds the last frame for `HOLD_S` seconds. `compose_frame` builds every frame, so tests can
compare it with snapshots and with frames decoded from a video.
"""

import contextlib
import os
import shutil
import subprocess
import tempfile
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import pygame

from farm.app import Playback, overlay, species_count
from farm.render.assets import check_assets, load_assets
from farm.render.background import opaque_surface
from farm.render.brain_view import OVERLAY_ALPHA
from farm.render.frame import HUD_BACKGROUND, HUD_TEXT_COLOR, FrameRenderer, Overlay
from farm.replay import Replay
from farm.sim.world import World

VIDEO_SIZE = (1920, 1080)
FPS = 30
"""Frames per second: one tick per frame, so a video plays in real time."""
FIELD_RECT = pygame.Rect(0, 4, 1920, 1072)
"""Where the field goes in a video frame: the full width, between two 4-pixel black bars."""
BRAIN_MARGIN = 12
BRAIN_RECT = pygame.Rect(0, 0, 640, 400)
BRAIN_RECT.bottomright = (FIELD_RECT.right - BRAIN_MARGIN, FIELD_RECT.bottom - BRAIN_MARGIN)
"""Where the brain view goes in a video frame, in video pixels: the field's bottom-right
corner, as in a snapshot, but drawn after scaling."""
HOLD_S = 3
"""Seconds the last frame is held at the end of a video."""
HOLD_FRAMES = HOLD_S * FPS

GRID_COLUMNS = 2
GRID_CELLS = 4
"""The grid video is 2 × 2: four milestones side by side."""
CELL_SIZE = (960, 540)
CELL_FIELD = pygame.Rect(0, 2, 960, 536)
"""Where the field goes in a grid cell: the full width, between two 2-pixel black bars."""
GRID_FILE = "grid.mp4"
LABEL_FONT_SIZE = 32
LABEL_MARGIN = 14
"""Space between a cell's label and the cell's top-left corner."""
LABEL_PADDING = (14, 7)

FFMPEG_MISSING = "farm record needs ffmpeg on the PATH (https://ffmpeg.org)"
ENCODING = (
    *("-an", "-c:v", "libx264", "-preset", "medium", "-crf", "23"),
    *("-pix_fmt", "yuv420p", "-movflags", "+faststart", "-f", "mp4"),
)
"""H.264 in yuv420p, which every current browser plays, with the index at the start so a
`<video>` starts before the file has loaded. CRF 23 keeps the brain view's text sharp."""
ERROR_LINES = 5
"""Lines of ffmpeg's messages quoted in an error."""


class RecordError(RuntimeError):
    """A video could not be written."""


def find_ffmpeg() -> str:
    """The path of ffmpeg. Raises `RecordError` if it is not on the PATH."""
    path = shutil.which("ffmpeg")
    if path is None:
        raise RecordError(FFMPEG_MISSING)
    return path


@contextlib.contextmanager
def headless() -> Iterator[None]:
    """pygame without a window, for the length of the block. If pygame's display is already
    up, as in tests, it is used as it is and left up."""
    if pygame.display.get_init():
        yield
        return
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    pygame.display.init()
    try:
        pygame.display.set_mode((1, 1))
        yield
    finally:
        pygame.quit()


def new_canvas() -> pygame.Surface:
    """A 1920 × 1080 video frame with no alpha channel."""
    return opaque_surface(VIDEO_SIZE)


def compose_frame(
    renderer: FrameRenderer, world: World, overlay: Overlay, canvas: pygame.Surface
) -> pygame.Surface:
    """Draw the video frame of `world` at its current tick into `canvas` and return it: the
    field as `renderer` draws it with `overlay`, scaled into `FIELD_RECT`, and, if
    `overlay.brain`, the brain view in `BRAIN_RECT`."""
    field = renderer.render(world, replace(overlay, brain=False))
    canvas.fill((0, 0, 0))
    canvas.blit(pygame.transform.smoothscale(field, FIELD_RECT.size), FIELD_RECT)
    if overlay.brain:
        renderer.draw_brain(canvas, BRAIN_RECT, world, overlay, OVERLAY_ALPHA)
    return canvas


class VideoWriter:
    """Writes frames to an `.mp4` through ffmpeg, as a context manager.

    Frames go to a `.partial` file next to `out`, which replaces `out` only when ffmpeg has
    finished without error. If anything goes wrong, including Ctrl+C, ffmpeg is stopped and
    the partial file deleted, so no unfinished video is ever left at `out`.
    """

    def __init__(self, out: Path, size: tuple[int, int] = VIDEO_SIZE, fps: int = FPS) -> None:
        self.out = Path(out)
        self.partial = self.out.with_name(f"{self.out.name}.partial")
        self.size = size
        self.fps = fps
        self.frames = 0
        """Frames written so far."""

    def __enter__(self) -> "VideoWriter":
        ffmpeg = find_ffmpeg()
        self.out.parent.mkdir(parents=True, exist_ok=True)
        # A file, not a pipe: ffmpeg can never block on its messages while we write frames.
        self._log = tempfile.TemporaryFile()
        w, h = self.size
        command = [
            *(ffmpeg, "-hide_banner", "-loglevel", "error", "-y"),
            *("-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(self.fps)),
            *("-i", "pipe:0", *ENCODING, str(self.partial)),
        ]
        self._process = subprocess.Popen(
            command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=self._log
        )
        return self

    def write(self, frame: pygame.Surface) -> None:
        """Send one frame, which must be `size`."""
        try:
            self._process.stdin.write(pygame.image.tobytes(frame, "RGB"))
        except BrokenPipeError:  # ffmpeg stopped early
            self._process.wait()
            raise RecordError(f"ffmpeg failed writing {self.out}: {self._messages()}") from None
        self.frames += 1

    def __exit__(self, kind, error, traceback) -> None:
        try:
            if kind is None:
                self._finish()
            else:
                self._abort()
        finally:
            self._log.close()

    def _finish(self) -> None:
        self._process.stdin.close()
        if self._process.wait() != 0:
            self._discard()
            raise RecordError(f"ffmpeg failed writing {self.out}: {self._messages()}")
        try:
            os.replace(self.partial, self.out)
        except OSError as error:
            self._discard()
            raise RecordError(f"cannot write {self.out}: {error}") from None

    def _abort(self) -> None:
        self._process.kill()
        self._process.wait()
        with contextlib.suppress(BrokenPipeError):
            self._process.stdin.close()
        self._discard()

    def _discard(self) -> None:
        if self.partial.is_file():
            self.partial.unlink()

    def _messages(self) -> str:
        self._log.seek(0)
        lines = self._log.read().decode(errors="replace").strip().splitlines()
        return " / ".join(lines[-ERROR_LINES:]) or "no message"


def milestone_file(generation: int) -> str:
    """The name of a milestone generation's video."""
    return f"gen_{generation:04d}.mp4"


@dataclass(frozen=True)
class Recorded:
    """What one video holds."""

    out: Path
    end_tick: int
    """The tick its round ended."""
    seconds: float
    """The round's length, in simulated seconds."""
    frames: int


def video_frames(
    replay: Replay, world: World, renderer: FrameRenderer, playback: Playback
) -> Iterator[pygame.Surface]:
    """Every frame of the video of `world`'s round, from its current tick: one per tick until
    the round ends, then the last one `HOLD_FRAMES` more times. The highlight and the brain
    view follow `playback`, as in the watch window. Each frame is the same canvas, redrawn:
    use it before asking for the next."""
    canvas = new_canvas()
    while True:
        frame = compose_frame(renderer, world, overlay(replay, world, playback), canvas)
        yield frame
        if world.round_over:
            break
        world.step()
    for _ in range(HOLD_FRAMES):
        yield frame


def record_video(
    replay: Replay,
    out: Path,
    species: int = 0,
    brain: bool = True,
    report: Callable[[str], None] = print,
) -> Recorded:
    """Record `replay`'s round to `out`, highlighting species number `species`, with its
    brain view if `brain`. Reports one line when the video is written."""
    check_assets(replay.config)
    find_ffmpeg()
    with headless():
        world = replay.new_world()
        renderer = FrameRenderer(replay.config, world.layout, load_assets(replay.config))
        playback = Playback(species_count(replay), species=species, brain=brain)
        with VideoWriter(out) as writer:
            for frame in video_frames(replay, world, renderer, playback):
                writer.write(frame)
    recorded = Recorded(Path(out), world.tick, world.seconds, writer.frames)
    report(f"wrote {out}: a round of {recorded.seconds:.1f} s, {recorded.frames} frames")
    return recorded


def cell_rect(index: int) -> pygame.Rect:
    """Where cell `index` of the grid goes, in list order from the top left."""
    w, h = CELL_SIZE
    return pygame.Rect((index % GRID_COLUMNS) * w, (index // GRID_COLUMNS) * h, w, h)


def grid_label(label: str, world: World) -> str:
    """A cell's label: `label`, then when its round ended once it has."""
    if not world.round_over:
        return label
    return f"{label} · round over at {world.seconds:.1f} s"


def draw_label(surface: pygame.Surface, font: pygame.font.Font, text: str, topleft) -> None:
    """`text` in a dark, rounded pill like the HUD's, with its top-left corner at `topleft`."""
    label = font.render(text, True, HUD_TEXT_COLOR)
    pad_x, pad_y = LABEL_PADDING
    pill = pygame.Surface(
        (label.get_width() + 2 * pad_x, label.get_height() + 2 * pad_y), pygame.SRCALPHA
    )
    pygame.draw.rect(pill, HUD_BACKGROUND, pill.get_rect(), border_radius=pill.get_height() // 2)
    pill.blit(label, (pad_x, pad_y))
    surface.blit(pill, topleft)


def grid_frames(
    replays: Sequence[Replay], labels: Sequence[str], renderer: FrameRenderer
) -> Iterator[pygame.Surface]:
    """Every frame of the grid video of four rounds: each in its cell, labeled, all from tick
    0 at once. A cell whose round has ended keeps its last frame; after the last round ends,
    the whole grid is held `HOLD_FRAMES` more times. `renderer` must have its HUD and gauges
    off. Each frame is the same canvas, redrawn: use it before asking for the next."""
    worlds = [r.new_world() for r in replays]
    font = pygame.font.Font(None, LABEL_FONT_SIZE)
    canvas = new_canvas()
    held: list[pygame.Surface | None] = [None] * len(worlds)
    """The last frame of each cell whose round has ended."""
    while True:
        canvas.fill((0, 0, 0))
        for k, (rep, world, label) in enumerate(zip(replays, worlds, labels, strict=True)):
            cell = cell_rect(k)
            field = held[k]
            if field is None:
                frame = renderer.render(world, Overlay(elite=rep.elite))
                field = pygame.transform.smoothscale(frame, CELL_FIELD.size)
                if world.round_over:
                    held[k] = field
            canvas.blit(field, CELL_FIELD.move(cell.topleft))
            corner = (cell.left + LABEL_MARGIN, cell.top + LABEL_MARGIN)
            draw_label(canvas, font, grid_label(label, world), corner)
        yield canvas
        if all(world.round_over for world in worlds):
            break
        for world in worlds:
            if not world.round_over:
                world.step()
    for _ in range(HOLD_FRAMES):
        yield canvas


def grid_renderer(replays: Sequence[Replay]) -> FrameRenderer:
    """One renderer for every cell of a grid, with the HUD and gauges off: the rounds come from
    one run, so they share the farm."""
    config = replays[0].config
    renderer = FrameRenderer(config, replays[0].new_world().layout, load_assets(config))
    renderer.show_hud = False
    renderer.show_gauges = False
    return renderer


def record_grid(
    replays: Sequence[Replay],
    labels: Sequence[str],
    out: Path,
    report: Callable[[str], None] = print,
) -> Recorded:
    """Record the grid video of four rounds, labeled `labels`, to `out`."""
    if len(replays) != GRID_CELLS or len(labels) != GRID_CELLS:
        raise ValueError(f"a grid holds {GRID_CELLS} rounds, got {len(replays)}")
    check_assets(replays[0].config)
    find_ffmpeg()
    with headless():
        renderer = grid_renderer(replays)
        with VideoWriter(out) as writer:
            for frame in grid_frames(replays, labels, renderer):
                writer.write(frame)
    end = writer.frames - 1 - HOLD_FRAMES
    seconds = end / replays[0].config.world.ticks_per_second
    recorded = Recorded(Path(out), end, seconds, writer.frames)
    report(f"wrote {out}: four rounds, the longest of {seconds:.1f} s, {recorded.frames} frames")
    return recorded
