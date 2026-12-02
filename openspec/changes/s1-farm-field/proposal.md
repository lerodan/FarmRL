# Proposal

## Why

The repository has requirements (`docs/PRD.md`) and a delivery plan (`docs/SLICES.md`) but no code. Slice S1 creates the foundation every later slice builds on: a Python project, a headless deterministic simulation core, and a renderer that draws the farm. It also proves early that the simulation runs without any rendering library, which training (S4) depends on for speed.

## What Changes

- New `uv` Python project pinned to Python 3.12, with `numpy` and `pygame-ce` as dependencies and `pytest` and `ruff` for development.
- New `farm` command-line program with subcommands: `farm watch --empty` opens a window that runs the farm with apples only, and `farm snapshot --empty` writes one rendered frame to a PNG file without opening a window.
- A single configuration with the PRD §4 defaults for the world and the apples.
- The fenced farm layout: a 2150 × 1200 world (close to 16:9, so it fills a slide) on a 43 × 24 grid of 50-unit tiles, a fence around the border with an opening at each corner, and a stone courtyard in the center.
- Apple supply: 70 apples at round start, one more every 4 ticks, at most 110, all placed from a seed.
- Rendering of the farm with the assets in `assets/`: ground, a decoration layer that looks the same in every run, the courtyard, the fence, the apples, and a small HUD with the tick, the simulated time and the apple count out of the cap.
- The window scales to fit the screen; `--scale` overrides it.
- The apple asset `assets/Glossy Red Apple Icon.png` is renamed to `assets/apple.png`.

## Capabilities

### New Capabilities

- `simulation-core`: the headless simulation clock, its configuration, seeded determinism, and independence from any rendering library.
- `farm-layout`: the geometry of the farm: world size, tile grid, fence, corner openings, the area inside the fence, and the central courtyard.
- `apple-supply`: how apples appear on the field: initial count, spawn schedule, cap, and placement.
- `farm-viewer`: the `farm` command-line program and what it shows: the watch window, the snapshot command, the drawn farm, apples and HUD, and fitting the window to the screen.

### Modified Capabilities

None. This is the first change in the project.

## Impact

- New files: `pyproject.toml`, `.python-version`, `uv.lock`, `src/farm/**`, `tests/**`, `README.md`.
- Renamed file: `assets/Glossy Red Apple Icon.png` → `assets/apple.png`. `assets/preview.png` and `assets/sample.png` are not used by the game and stay as they are.
- New runtime dependencies: `numpy`, `pygame-ce`. New development dependencies: `pytest`, `ruff`.
- No existing code is affected.
