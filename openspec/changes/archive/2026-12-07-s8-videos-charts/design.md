# Design

## Context

See proposal.md for why. What exists, and shapes the approach:

- `app.snapshot` already plays a `Replay` headless (SDL's dummy video driver) and renders one frame with `FrameRenderer.render(world, overlay)`, where `app.overlay(replay, world, playback)` builds the stars, highlight and brain view exactly as the watch window does at the start. A video is that, once per tick.
- `FrameRenderer.render` draws the brain view into the 2150 × 1200 frame at 640 × 400 frame pixels. Scaled to 1920 wide, its smallest labels (14 px) would land near 12 px and blur.
- `BrainPainter.draw` already draws the view into any rectangle of any surface; `FrameRenderer._draw_brain` picks the critter, rank and weights for it.
- `Run.generation(n)` reads `generations/gen_NNNN.npz` or, failing that, a level file; `evaluation.resolve_generations` resolves `last` against `available_generations()` and names every missing generation. `levels.smooth` is the 9-generation moving average the levels already use.
- The reference run in `reference/` has no `generations/`. Its levels hold generations 0, 12, 40, 94 and 299. The local run `runs/20261204-193439_reference/` has all 300 generations, and its `config.json`, `metrics.csv`, `best.npz` and level files are byte-identical to `reference/`.
- `.gitignore` already ignores `*.mp4`. ffmpeg 9.0 is installed; matplotlib is not a dependency yet.
- Measured with a throwaway probe on the reference run's `best` level: rendering, scaling to 1920 × 1072 and piping RGB to `libx264` runs at about 110 frames per second, render-bound. CRF 23 gives about 2.7 Mbit/s, so a 180 s round is about 60 MB; CRF 28 gives 1.5 Mbit/s with the brain view's labels still readable.

## Goals / Non-Goals

**Goals:**
- One module per output: `farm/record.py` (pygame, ffmpeg) and `farm/charts.py` (matplotlib, numpy, no pygame).
- Every video frame is built by one pure function, so tests can compare it with snapshots and with decoded video frames.
- Recording all milestone videos and the grid of the reference run takes minutes, not tens of minutes.

**Non-Goals:**
- Videos faster or slower than real time, trimming (`--start`, `--seconds`), audio, or other resolutions.
- Interactive charts. The slides show static images; the numbers behind them stay in `metrics.csv` (see Risks).
- Recording the watch window's side panel. Videos only use the corner overlay.
- Committing the videos (decided with the user: they are rebuilt by one command).

## Decisions

### 1. The video frame

`compose_frame(renderer, world, overlay, canvas)` fills a 1920 × 1080 canvas: black, then `renderer.render(world, overlay without the brain)` smoothscaled to 1920 × 1072 and blitted at (0, 4), then, if `overlay.brain`, the brain view drawn straight onto the canvas at video resolution in a 640 × 400 rectangle whose bottom-right corner is 12 px from the field's (at (1908, 1064)), with the overlay's opacity (`OVERLAY_ALPHA`).

Drawing the view after scaling keeps its text sharp and makes it about 12% larger relative to the field than in a snapshot, which suits a slide. For that, `FrameRenderer._draw_brain` becomes public as `draw_brain(surface, rect, world, overlay, opacity)`; `render` and `render_panel` call it as before.

*Alternatives:* scale the snapshot frame, overlay included: blurrier, smaller labels. Render the field natively at 1920 × 1072: every asset, font and shadow is sized for 2150 × 1200, and the watched and recorded farms would differ.

### 2. Frames and timing

A video plays one frame per tick: frame k is the world at tick k, from 0 to the tick T the round ends (`world.round_over`), then the frame of tick T 90 more times (`HOLD_S = 3`). The loop is `compose; write; if over: break; world.step()`. `--until-all-dead` wraps the replay before the world is made, as in `watch`. A round always ends: the tick cap or, with `--until-all-dead`, the last death. `--empty` has neither, so it is a usage error.

The highlight and the brain view come from `app.Playback` and `app.overlay`, as in `snapshot`: `Playback(species_count(replay), brain=not args.no_brain)` with `playback.species` set to the index of `--highlight` in `config.critters.names` (0 by default). The species name is checked against the replay's own configuration once the replay is built, and an unknown name prints the valid names.

### 3. ffmpeg pipe

`VideoWriter(path)` is a context manager around `subprocess.Popen`:

```
ffmpeg -hide_banner -loglevel error -y
  -f rawvideo -pix_fmt rgb24 -s 1920x1080 -r 30 -i pipe:0
  -an -c:v libx264 -preset medium -crf 23 -pix_fmt yuv420p -movflags +faststart
  <out>.partial.mp4
```

- `write(canvas)` sends `pygame.image.tobytes(canvas, "RGB")`.
- On a clean exit, it closes stdin and waits. If ffmpeg returned 0, it moves the partial file to `out` with `os.replace`. Otherwise it deletes the partial file and raises `RecordError` with the end of ffmpeg's stderr.
- On any exception, including `KeyboardInterrupt`, it kills ffmpeg and deletes the partial file. No half-written video is ever left at the output path.
- ffmpeg's stderr goes to a temporary file, not a pipe, so a chatty ffmpeg can never block while we write frames.
- `shutil.which("ffmpeg")` is checked before any replay is played: "farm record needs ffmpeg on the PATH (https://ffmpeg.org)".
- The output's parent directory is created.

**Settings.**
- `yuv420p` and H.264 High play in every current browser.
- `+faststart` puts the index first, so a `<video>` starts before the file has loaded.
- CRF 23, not 28: the videos are not committed, so size matters less than how sharp the brain view's text is on a projector.

*Alternative:* write PNG frames, then encode. That means about 5400 files of 2 MB per video, for no gain.

### 4. Milestones

- **The flag.** `--milestones` joins `--gen`, `--level` and `--best` in `record`'s mutually exclusive group. `_add_mode` returns that group so `record` can add to it. The flag uses `nargs="?"` with the constant `0,10,50,last`, parsed by `_generation_list`.
- **Resolving.** The list is resolved with `evaluation.resolve_generations`, before ffmpeg starts or any video is written. Its `EvaluationError` becomes the command's error, so `0,20` on the reference run names generation 20 and lists what is available.
- **Recording.** Each generation is recorded with `replay.generation(run, n, seed)` to `<out-dir>/gen_NNNN.mp4`.
- **Output.** `--out-dir` defaults to `presentation/assets/videos`. `--out` and `--milestones` are mutually exclusive, and so are `--out-dir` and a single video.
- **Progress.** One line before each video and one after, with the round's length and the frame count.

### 5. Grid

- **Size.** `--grid` needs `--milestones` with exactly four entries. The CLI checks the count before resolving, since `last` counts as one.
- **Rendering.** One `FrameRenderer` renders all four worlds in turn, with `show_hud = False` (new switch, like `show_gauges`) and `show_gauges = False`. Each overlay has the stars and no highlight or brain view. This works because all milestones come from one run, so they share the same configuration and background. Each render is smoothscaled to 960 × 536 into its cell at (col × 960, row × 540 + 2), in list order from the top left.
- **Labels.** A pill in the cell's top-left corner, drawn at video resolution in the HUD's colors (`HUD_BACKGROUND`, `HUD_TEXT_COLOR`), with a 32 px font, reads `Generation 10`. Once the cell's round is over, it reads `Generation 0 · round over at 45.0 s`.
- **Finished rounds.** A cell whose round has ended keeps its last scaled image, so it is not rendered again.
- **Length.** The grid lasts until every round has ended, plus 90 held frames.
- **Recording time.** The grid renders four frames per tick, so it takes about four times as long as one video: roughly 3 to 4 minutes for 5400 ticks.

*Alternative:* encode the four milestone videos first, then tile them with ffmpeg's `xstack`. It is faster, but the cells would carry the full-size HUD, gauges and brain view, shrunk until they are unreadable. Cells built for their size read better.

### 6. Charts

`charts.py` builds the series with numpy and draws them with matplotlib under the `Agg` backend. matplotlib is imported only by `farm plot`, so the other commands start as before.

- **Data.**
  - `load_series(run)` reads `metrics.csv` into, per species, arrays over generations: best, mean and median fitness, apples, caught and starved.
  - Fitness is converted to seconds (`/ ticks_per_second`).
  - Alive at the end is `per_species − caught − starved`.
  - The trend is `levels.smooth` (±4 generations, so 9).
  - `last` in `--milestones` is the last generation in `metrics.csv`. A milestone past it is an error.
- **Figures.**
  - Each figure is 12 × 6.75 in. The PNG is saved at 160 dpi, so it is 1920 × 1080; the SVG has the same aspect.
  - `fitness`: three panels with a shared y-axis (seconds alive) and a dashed hairline at the tick cap (180 s), labeled "round cap".
  - `deaths`: three panels, each a stacked area of the trend of caught, starved and alive at the end, bottom to top, reaching `per_species`. The subtitle says the bands are a 9-generation average.
  - `apples`: one panel with a line per species, apples eaten per critter.
  - Raw lines are 1 px at 30% opacity. Trend lines are 2.2 px.
  - Milestones are dotted vertical hairlines with the generation number above the panel, nudged apart when two are close (0 and 10). Each subtitle ends with "dotted: the generations in the videos".
- **Look.** It follows the dataviz reference palette, dark mode, which the brain view already uses.
  - Surface `#191919`; primary ink `#efefef` for titles; secondary ink `#9c9c9c` for ticks, axis titles, legend and milestone labels.
  - Gridlines are horizontal only, `#303030`. Axes are left and bottom only, `#474747`.
  - Series take categorical slots 1 to 3 in each chart's own series order. The slots are blue `#338ced`, orange `#e76624` and aqua `#00a888`:
    - fitness: mean, median, best
    - deaths: alive, caught, starved
    - apples: bird, rabbit, mouse
  - The validator passes these three all-pairs on `#191919`: worst CVD ΔE 12.8, worst normal-vision ΔE 19.4, all above 3:1 contrast. That covers small multiples and stacks.
  - Stacked bands are a wash of their slot color at 45% opacity, not saturated blocks, and are separated by a 1 pt edge in the surface color. Bands at least 3 critters thick at the last generation are named inside the rightmost panel in white.
  - Every chart has one legend above its panels, with labels in ink, never in the series color. The rightmost panel's trend lines also carry direct labels at their right ends.
  - Fonts are matplotlib's DejaVu Sans, with text kept as paths in the SVG, so it renders the same without the font.
- **Same bytes every time.**
  - `rcParams["svg.hashsalt"] = "farm"`.
  - `savefig(..., metadata={"Date": None})` for SVG and `{"Software": None}` for PNG.
  - Nothing random. Two runs write identical files with the same matplotlib version. `uv.lock` pins that version.

*Alternative:* Draw the charts with pygame, which needs no new dependency, but axes, ticks and SVG output would all be hand-built. The PRD already names matplotlib.

### 7. The reference run's milestones

Copy `gen_0010.npz` and `gen_0050.npz` from `runs/20261204-193439_reference/generations/` into `reference/generations/`. That run is the one the reference was copied from: its other files are byte-identical to `reference/`, and `farm train --generations 300 --name reference` rebuilds it byte for byte.

`available_generations()` then lists 0, 10, 12, 40, 50, 94 and 299, so `last` is still 299 and `farm eval --run reference` still writes the same `eval.csv`. `test_reference.py` checks the following instead of the absence of `generations/`:
- the folder holds exactly those two files;
- their fitness statistics equal their rows in `metrics.csv`;
- each replays to its saved results.

### 8. Command line

| Command | Takes |
| --- | --- |
| `farm record` | `--random` or `--run DIR` with one of `--gen`, `--level`, `--best` or `--milestones [LIST]` |
| | `--seed`, `--until-all-dead`, `--highlight SPECIES`, `--no-brain` |
| | `--out FILE` (one video) or `--out-dir DIR` (milestones, default `presentation/assets/videos`) |
| | `--grid` (with four milestones) |
| `farm plot` | `--run DIR`, `--out-dir DIR` (default `presentation/assets/charts`), `--milestones LIST` (default `0,10,50,last`) |

Usage errors are reported by argparse, before anything runs:
- `--empty`
- `--out` together with `--milestones`
- `--milestones` without `--run`
- `--grid` without four milestones
- a single video without `--out`

## Risks / Trade-offs

- **[Videos are not in the repository, so a fresh clone cannot play the deck until they are recorded]** → One command, `farm record --run reference --milestones --grid` (about 6 minutes), documented in the README and in S9. Frames are deterministic, so rebuilt videos show the same rounds.
- **[ffmpeg's encoder could change the bytes between versions]** → Tests compare decoded frames with composed frames within a small tolerance, never file bytes. Only the charts are byte-compared.
- **[Chart bytes depend on the matplotlib and FreeType versions]** → Pinned by `uv.lock`. The reproducibility test writes twice in one environment. If a matplotlib upgrade changes the committed charts, plot again and commit.
- **[Static charts skip the dataviz method's hover layer and table view]** → They are images on slides, not pages. The table is `metrics.csv`, and the presenter states the numbers that matter (S9 checks them against the reference run).
- **[Recording time grows with round length]** → About 110 frames per second for one video and about 4 times slower for the grid. The milestones and the grid of the reference run take about 6 minutes, printed as they go.
- **[An ffmpeg without libx264]** → ffmpeg fails at once, and its message (unknown encoder) is shown. The README states the requirement.
- **[A big brain view covers more of the field in videos]** → 640 × 400 of 1920 × 1072 is the same corner the snapshots use, about 12% of the area. `--no-brain` records without it.

## Migration Plan

- `reference/` gains `generations/gen_0010.npz` and `gen_0050.npz`. Older clones keep working, and nothing else in a run directory changes.
- No configuration or simulation change, so runs, levels, the reference run and every existing test stay valid.
- Rollback: remove the two commands, the two modules and the two generation files. Nothing else depends on them.
