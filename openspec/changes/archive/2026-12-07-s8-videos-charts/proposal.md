# Proposal

## Why

The presentation (S9) tells its story through videos of the critters at milestone generations and through charts of how each species learned. Today the farm can only be watched live, in a window, or captured as a single PNG, and `metrics.csv` is a table nobody reads on a slide. Slice S8 produces those media files from the reference run, now that the brain view (S7) and the farm art and gate (S7a) are in place, so what is recorded is what the deck will show.

## What Changes

- **`farm record`.** A new command that plays a round off-screen and pipes its frames to ffmpeg, writing an H.264 `.mp4` at 30 fps and 1920 × 1080 that plays in a browser. It accepts the same rounds as `farm snapshot` (`--random`, or `--run` with `--gen`, `--level` or `--best`, plus `--seed` and `--until-all-dead`). One tick is one frame, from tick 0 to the end of the round, then the last frame is held for 3 seconds.
- **Video frame.** The 2150 × 1200 field is scaled to the full width (1920 × 1072, with 4-pixel black bars above and below). The highlighted critter's brain view is drawn over the bottom-right corner, at the video's own resolution so its labels stay sharp. `--highlight SPECIES` picks which species is highlighted (the first species by default), and `--no-brain` leaves the view out.
- **Milestones.** `farm record --run DIR --milestones` records one video per milestone generation, by default 0, 10, 50 and the last, into `presentation/assets/videos/` (or `--out-dir`), named `gen_0000.mp4` and so on. `--grid` adds `grid.mp4`: the four milestones side by side in a 2 × 2 grid, each labeled with its generation, playing at once until the longest round ends.
- **`farm plot`.** A new command that turns a run's `metrics.csv` into three charts per run, each as SVG and PNG, on a dark background, into `presentation/assets/charts/` (or `--out-dir`): fitness per species (best, mean and median seconds alive), how each species' critters ended their round (caught, starved or still alive), and apples eaten per critter, every species on one chart. Raw values per generation are drawn faint under a smoothed line, and the milestone generations are marked. Plotting the same run twice writes identical files.
- **Reference run keeps two more generations.** `reference/generations/` holds generations 10 and 50 (about 150 KB each), copied from the run that `farm train --generations 300 --name reference` rebuilds byte for byte, so the milestone videos can be recorded from `reference/` alone. The other generations stay out of the repository.
- **Media in the repository.** The charts are committed. The videos are not: `*.mp4` stays git-ignored, and one `farm record` command rebuilds them, the same frames every time. PRD criterion S5 changes accordingly.
- **New dependency.** `matplotlib`, for the charts (named in the PRD's tech stack). ffmpeg must be on the PATH to record; without it, `farm record` stops with an error that says so.

## Capabilities

### New Capabilities

- `video-recording`: `farm record`: which rounds it records, the video format and frame layout, the brain view and highlight in videos, milestone videos and the 2 × 2 grid, where files go, and its errors (no ffmpeg, a generation that is not available).
- `metric-charts`: `farm plot`: which charts it draws from `metrics.csv`, what each shows, their look, the files it writes, and that they are reproducible.

### Modified Capabilities

- `farm-viewer`: the `farm` command also offers `record` and `plot`.
- `reference-run`: `reference/` also holds generations 10 and 50 in `generations/`, which match its `metrics.csv` and replay to their saved results, and the milestone videos and the charts can be made from it alone.

## Impact

- New code: `src/farm/record.py` (the video loop, frame composition, the ffmpeg pipe and the grid, pygame), `src/farm/charts.py` (matplotlib, no pygame), plus tests.
- Changed code: `render/frame.py` (a public way to draw the brain view onto any surface, and a switch to hide the HUD), `cli.py` (`record` and `plot`), `pyproject.toml` and `uv.lock` (matplotlib).
- New files: `reference/generations/gen_0010.npz` and `gen_0050.npz`; `presentation/assets/charts/*.svg` and `*.png`.
- Docs: `README.md` (recording and plotting, the reference run's two generations), the PRD (§7 reference run, §8.2 and §8.4 video and charts, §11 criterion S5) and `docs/SLICES.md` (S8 delivers, videos git-ignored).
- The simulation and training do not change: the reference run keeps its configuration, results and evaluation.
