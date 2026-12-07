# Tasks

## 1. The reference run's milestone generations

- [x] 1.1 Check that `runs/20261204-193439_reference/` still has `config.json`, `metrics.csv`, `best.npz` and `levels/*.npz` byte-identical to `reference/`, then copy its `generations/gen_0010.npz` and `gen_0050.npz` into `reference/generations/` (design §7). Verify with `cmp` on every compared file and that `Run.available_generations()` of `reference/` is `[0, 10, 12, 40, 50, 94, 299]`.
- [x] 1.2 Update `tests/test_reference.py` (design §7). Replace the check that `generations/` is absent with checks for:
  - "Files of the reference run": exactly `gen_0010.npz` and `gen_0050.npz`.
  - "Fitness agrees with the metrics": best, mean and median per species equal the generation's `metrics.csv` row.
  - "The milestones still replay": generations 10 and 50 replayed headless with their saved seeds reproduce their saved ticks alive, apples eaten and outcomes.

  Verify that `uv run pytest tests/test_reference.py` passes, including "Evaluating the reference run" (`eval.csv` byte-identical).
- [x] 1.3 Document the two generation files in `README.md` (the reference run section: what `reference/` holds and why) and in PRD §7 (reference run). Verify that `uv run farm snapshot --run reference --gen 10 --ticks 300 --out <scratch>/g10.png` and `--gen 50` work as written.

## 2. Video frames and the ffmpeg writer

- [x] 2.1 In `render/frame.py`, make `_draw_brain` public as `draw_brain(surface, rect, world, overlay, opacity)` and add `show_hud` (default on), which skips `draw_hud` when off (design §1 and §5). Verify that every existing test in `tests/test_render.py`, `tests/test_brain_view.py` and `tests/test_farm_art.py` passes unchanged, and add a test that a frame rendered with `show_hud = False` equals one with the HUD outside the HUD pill's rectangle and differs inside it.
- [x] 2.2 Create `src/farm/record.py` with the video constants (1920 × 1080, field 1920 × 1072 at y = 4, brain view 640 × 400 at bottom-right (1908, 1064), `HOLD_S = 3`) and `compose_frame(renderer, world, overlay, canvas)` (design §1). Add tests in a new `tests/test_record.py` for "The field in a frame":
  - The top and bottom 4 rows are black.
  - With the brain view off, the field equals `smoothscale` of `renderer.render` without the brain view.
  - "Brain view on by default": with the brain view on, the field differs from that only inside the 640 × 400 rectangle, and that rectangle shows the brain view's background color at a corner.
  - "Without the brain view": the rectangle shows the field.
- [x] 2.3 Add `VideoWriter` (ffmpeg via `subprocess`, stderr to a temporary file, a `.partial.mp4` moved into place on success; on error or interrupt, ffmpeg is killed and the partial file deleted) and `RecordError`, with the ffmpeg check (design §3). Verify with tests, skipped when ffmpeg is missing:
  - "Format of a recorded video": `ffprobe` reports one h264 stream, 1920 × 1080, 30/1 fps, yuv420p, no audio, for 10 written frames.
  - "No ffmpeg": with `PATH` emptied, `RecordError` says that ffmpeg is needed and no file exists.
  - A failing ffmpeg: an invalid output such as a directory path raises `RecordError` with ffmpeg's message and leaves no partial file.
  - "Interrupted recording": a `KeyboardInterrupt` raised after 5 frames leaves no file at the output path and no partial file.
- [x] 2.4 Add `record_video(replay, out, species, brain)` (design §2): one frame per tick until the round ends, then 90 held frames, with the highlight and brain view from `app.Playback` and `app.overlay`, printing one line when done. Verify with tests on a small configuration whose round ends within about 60 ticks:
  - "Length of a video": `ffprobe` counts T + 91 frames, where T is the tick the round ended.
  - "Same frames every time": frames decoded from the video (ffmpeg to raw RGB) match `compose_frame` at ticks 0, T/2 and T, and the last frame matches tick T. The mean absolute difference is under 3 per channel.
  - Two recordings of the same replay compose identical frames.

## 3. `farm record` for one video

- [x] 3.1 Add the `record` subcommand to `cli.py` (design §8). It takes `_add_mode` (now returning its group), `--seed`, `--until-all-dead`, `--highlight`, `--no-brain` and `--out`; `--empty` is a usage error; it checks ffmpeg before building the replay; and it checks `--highlight` against the replay's species names. Verify with subprocess tests:
  - "Recording random brains": `main(["record", "--random", "--seed", "3", "--out", ...])`, with the default configuration patched to a 30-tick cap so the test stays fast, writes a video of 31 + 90 frames of the same round as `replay.random_brains(config, 3)`.
  - "Nothing would end": `--empty` is a usage error and writes no file.
  - "Unknown species": `--highlight fox` lists bird, rabbit and mouse and writes no file.
  - A missing `--out` is a usage error.
  - "Help lists the subcommands": `farm --help` lists `record` and `plot`.
- [x] 3.2 Record the reference run's `best` level with `uv run farm record --run reference --level best --highlight rabbit --out <scratch>/best_rabbit.mp4` and extract frames at 10 s and 60 s with ffmpeg. Verify by looking at them that the field, HUD, stars, highlight ring, sensor lines and brain view are sharp and readable at 1920 × 1080 and that the brain view shows a rabbit ("Highlighting the rabbits"). Adjust the brain view's video rectangle in design §1 if the labels are too small.
- [x] 3.3 Document `farm record` in `README.md` (a "Recording videos" section: the command, the format, the brain view and `--highlight`, `--no-brain`, ffmpeg needed, videos git-ignored) and in PRD §8.2 (video frame: field 1920 × 1072 and brain view at video resolution) and §8.4 (record options). Verify that every documented command runs as written.

## 4. Milestone videos and the grid

- [x] 4.1 Add `--milestones [LIST]` (default constant `0,10,50,last`) to `record`'s mutually exclusive group and `--out-dir` (default `presentation/assets/videos`). Resolve the list with `evaluation.resolve_generations` before writing anything and record `gen_NNNN.mp4` for each (design §4). Verify with tests:
  - The file names for `0,last` on a small trained run in `tmp_path`, created with `farm train --generations 2`.
  - "A milestone that is not available": `--run reference --milestones 0,20` names generation 20 and writes no video.
  - Usage errors for `--out` with `--milestones` and for `--milestones` without `--run`.
- [x] 4.2 Add `record_grid(replays, labels, out)` (design §5): one shared renderer with the HUD, gauges, highlight and brain view off; 960 × 536 cells in list order; the label pill, which reads `Generation N`, then `Generation N · round over at S s`; finished cells held; 90 frames held at the end. Verify with tests on four small replays whose rounds end at different ticks:
  - "The grid of the reference run" (the shape of it): the frame count is max T + 91, and each cell sits at its expected position.
  - "A round ends first": a finished cell's pixels stay the same from its end to the end of the video, and its label says the round is over.
  - "Contents of a grid cell": the cell holds no HUD pill, gauges, highlight ring or brain view.
- [x] 4.3 Add `--grid` (four milestones, else a usage error) to `record` and write `grid.mp4` after the milestone videos. Verify with a test for "Not four milestones" (`--milestones 0,50,last --grid` is a usage error that writes nothing). Then run `uv run farm record --run reference --milestones --grid --out-dir <scratch>/videos` and verify:
  - it writes the five files, printing a line per video;
  - each `ffprobe` duration equals its round length plus 3 s;
  - frames extracted from `grid.mp4` at 30 s and 120 s show four labeled cells, with generation 0's cell saying its round is over at 120 s.
- [x] 4.4 Document milestones and the grid in `README.md` ("Recording videos": the default list, file names, `--out-dir`, `--grid`, how long it takes) and PRD §8.4. Verify that the documented commands run as written.

## 5. Charts

- [x] 5.1 Add matplotlib with `uv add matplotlib`. Verify that `uv run python -c "import matplotlib"` works, that `uv.lock` pins it, and that `farm watch --help` does not import matplotlib (a test checks that importing `farm.cli` and `farm.app` leaves `matplotlib` out of `sys.modules`).
- [x] 5.2 Create `src/farm/charts.py` with `load_series(run)` and the milestone resolution against `metrics.csv` (design §6). Verify with tests on `reference/`:
  - fitness is in seconds (gen 0 bird best = 1349 / 30);
  - "Reading the deaths chart": alive + caught + starved = 40 at every generation;
  - the trend equals `levels.smooth` of the raw values;
  - `last` resolves to 299;
  - a milestone past the last generation is an error.
- [x] 5.3 Draw the `fitness`, `deaths` and `apples` figures and write each as SVG and PNG (design §6: dark theme, slots 1 to 3, raw faint under trend, tick-cap line, milestone lines, one legend, direct labels, deterministic metadata). Verify with tests for:
  - "Charts of the reference run": six files, each PNG 1920 × 1080, and each SVG parses as XML;
  - "Plotting again": two directories, byte-identical files;
  - a test that the figures have the expected panels (3, 3 and 1 axes), legend labels (mean, median and best; alive, caught and starved; bird, rabbit and mouse) and milestone lines at 0, 10, 50 and 299.

  Run `node scripts/validate_palette.js "#338ced,#e76624,#00a888" --mode dark --pairs all` from the dataviz skill and verify that it passes.
- [x] 5.4 Add the `plot` subcommand (`--run`, `--out-dir`, `--milestones`; "Not a run" error) to `cli.py`. Verify with subprocess tests for "Charts of the reference run" into `tmp_path` and "Not a run" (`--run docs`: error, no files).
- [x] 5.5 Render the reference run's charts into a scratch directory and look at the three PNGs. Check them against the dataviz anti-patterns list and verify that:
  - nothing overlaps;
  - the legend and direct labels are readable at slide size;
  - the round cap and the milestones are clear;
  - the rabbit's slower learning is visible.

  Adjust sizes in design §6 if not.
- [x] 5.6 Document `farm plot` in `README.md` (a "Charts" section: the command, the three charts and what they show, output folder, committed) and in PRD §8.4. Verify that the documented command runs as written.

## 6. Media for the presentation

- [x] 6.1 Run `uv run farm plot --run reference` and `uv run farm record --run reference --milestones --grid`. Verify that `presentation/assets/charts/` holds the six chart files and `presentation/assets/videos/` holds `gen_0000.mp4`, `gen_0010.mp4`, `gen_0050.mp4`, `gen_0299.mp4` and `grid.mp4`, and that `git status` shows the charts and no `.mp4`.
- [x] 6.2 Update PRD §11 criterion S5 and its measured line, and `docs/SLICES.md` S8. Say that the charts are committed and the videos are git-ignored and rebuilt by one command, and note in S9 that the deck needs `farm record` first. Verify that the PRD, SLICES and README tell the same story about where the media live.

## 7. Integration checks

- [x] 7.1 Run `uv run pytest`, `uv run ruff check`, `uv run ruff format --check` and `openspec validate s8-videos-charts --strict`. Verify that all pass, including `tests/test_reference.py`.
- [x] 7.2 Ask the user to open `presentation/assets/videos/gen_0299.mp4` and `grid.mp4` in a browser and the three charts in `presentation/assets/charts/`. Verify that the user confirms that the videos play and match what `farm watch --run reference --gen last --brain` shows, and that the charts open and read well (S8 "Done when").

## Workflow follow-up

- Commit only when the user asks.
- Archive the change with `/openspec-archive-change` after the user has confirmed task 7.2.
