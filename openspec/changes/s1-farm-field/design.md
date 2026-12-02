# Design

## Context

The repository holds only documents and the assets in `assets/`. See proposal.md for why this slice comes first and specs/ for the required behavior.

Facts that shape the approach:

- `uv` is installed and already has CPython 3.12.16; the system Python is 3.15.
- The world is 2150 × 1200, close to 16:9 so the farm fills a slide. It was 1600 × 1200 (4:3) until the user, on an ultrawide monitor, asked for more width during implementation; the 16:9 shape was chosen over an ultrawide world because the videos end up on 16:9 slides.
- The development machine is an Apple Silicon Mac with a 5120 × 1440 desktop, so a 2150 × 1200 window fits at scale 1.0 there. Laptop screens are smaller, so the window still needs to fit itself to the screen.
- The tiles in `assets/` are 64 px; the PRD grid uses 50-unit tiles (1200 is not a multiple of 64).
- The animal sprites are 284 px (not used until S2); the apple sprite is 100 × 67 px.
- Later slices put up to 120 critters and 4 foxes in the same world, and S4 runs hundreds of rounds headless. Choices here must keep the simulation vectorizable and free of pygame.

## Goals / Non-Goals

**Goals:**
- A module layout whose boundaries hold for S2–S9: simulation, rendering, application loop, command line.
- One rendering path that produces a full-resolution frame, so the window, snapshots, and later the video recorder (S8) all draw the same pixels.
- A way to check the rendered farm without a display (`farm snapshot`), so the result can be inspected by reading a PNG.

**Non-Goals:**
- Critters, foxes, brains, rounds, training (S2–S4).
- Pause, speed control, replays (S5).
- Saving or loading configuration files. Runs start writing `config.json` in S4.
- High-DPI rendering on Retina screens. The window may look soft there; recorded videos (S8) render at full resolution anyway.

## Decisions

### 1. Tooling: `uv`, `src` layout, Python 3.12

`pyproject.toml` with `requires-python = ">=3.12,<3.13"`, a `.python-version` of `3.12`, and `[project.scripts] farm = "farm.cli:main"`. Runtime dependencies: `numpy`, `pygame-ce`. Development group: `pytest`, `ruff`. `matplotlib` waits for S8, when charts need it.

`pygame-ce` instead of `pygame`: same `import pygame` API, actively maintained, with wheels for recent Python versions on Apple Silicon. Python 3.12 instead of 3.15: pygame-ce and numpy are certain to have wheels for it.

Alternatives: `pip` with `venv`, or Poetry. `uv` is already installed, fast, and produces a lock file.

No machine-learning framework. Neuroevolution uses no gradients, so autograd, optimizers and GPU support from PyTorch or TensorFlow would go unused. Brains (S2) and the genetic algorithm (S4) are plain numpy, so the forward pass in code reads like the equations on the slides.

### 2. Module boundaries

```
src/farm/
  config.py        # frozen dataclasses with PRD defaults and validation
  sim/             # pure numpy, never imports pygame
    layout.py      # FarmLayout: tile grid, fence, openings, interior, courtyard
    world.py       # World: clock, random streams, apples, step()
  render/          # pygame only; reads sim state, never changes it
    assets.py      # load and scale images from assets/
    background.py  # static farm surface, rendered once
    frame.py       # draw one full-resolution frame: background, apples, HUD
  app.py           # watch loop and snapshot, window fitting
  cli.py           # argparse subcommands
tests/
```

Dependencies point one way: `cli → app → render → sim → config`. `sim` never imports `render`. This keeps training (S4) free of pygame and lets the brain and the genetic algorithm (S2, S4) sit beside `sim` without importing it.

### 3. Configuration: frozen dataclasses in one module

`FarmConfig` nests `WorldConfig` (size, tile size, ticks per second, courtyard size), `AppleConfig` (initial count, spawn interval, cap, radius) and `RenderConfig` (decoration seed and density, HUD font size). Defaults come from PRD §4. `__post_init__` validates: width and height are multiples of the tile size, the courtyard fits inside the fence, counts and intervals are positive, the initial apple count does not exceed the cap. Errors name the parameter.

Alternatives: a TOML or YAML file. Not needed yet; S4 will serialize the dataclasses to `config.json` for each run.

### 4. State as fixed-capacity numpy arrays

Apples live in two arrays sized to the cap: `apple_pos` with shape `(cap, 2)` and `apple_active` with shape `(cap,)`. A spawn fills the lowest inactive slot. Removing apples clears their `active` flags. In S2, eating becomes one distance computation between all critters and all slots, then a mask, with no Python loops.

Alternatives: a Python list of apple objects. It is simpler but cannot be vectorized, and S4's speed target needs vectorized ticks.

### 5. Randomness: one seed, independent named streams

A round seed builds a `numpy.random.SeedSequence`, which is split into one child generator per subsystem (apples now; critters and foxes later). Adding a subsystem in S2 or S3 therefore does not change where apples appear for a given seed. The decoration layer uses its own fixed seed from `RenderConfig`, unrelated to the round seed, so every round and every video shows the same farm.

Alternatives: one shared generator. Simpler, but every new random draw would shift all the draws after it, so the same seed would give a different apple layout from one slice to the next.

### 6. Layout computed once, shared by simulation and renderer

`FarmLayout` is built from the configuration and holds a `(rows, cols)` integer grid with tile kinds (ground, fence, opening, courtyard), the interior rectangle, the courtyard rectangle, and the opening centers. The simulation uses the interior rectangle for placement and clamping; the renderer walks the grid to draw tiles; S3 uses the opening centers to bring foxes in. Nothing else computes geometry.

### 7. Rendering: static background plus a per-frame overlay

At startup, tiles are scaled from 64 to 50 px with `smoothscale` and the static farm (grass, decoration, courtyard, fence) is drawn once onto a 2150 × 1200 surface. Each frame copies that surface, draws the apples and the HUD, and returns a full-resolution frame surface. The window scales that frame to its own size each frame; the snapshot writes it unscaled.

- Grass tiles get a random rotation of 0°, 90°, 180° or 270° from the decoration seed, so the field does not look like a repeated stamp.
- Decoration: each ground tile outside the courtyard gets, with a configured probability (default 0.15), either `floor_plants.png` or a `plants.png` overlay, rotated at random. Decoration is visual only.
- Paper: the background is filled with white before any tile is drawn. The sketch tiles fade to transparent at their edges; on white those edges read as light grid lines, as in the original art (on the default black they became heavy black lines).
- Fence: `floor_wall_damaged.png` is the straight segment. Its wall band runs along one edge of the tile, so each side is rotated to put the band on the inner edge of the ring, right at the boundary of the interior. The visible wall is then exactly where critters will stop. Facing outward would leave a 33-unit gap between the wall and where critters stop, which would read as an invisible barrier.
- Apples: `apple.png` cropped to its visible pixels and scaled to fit a box of 2.2 × the apple radius, aspect ratio kept, centered on the apple position.
- HUD: a semi-transparent dark box with `tick 60 · 2.0 s · apples 85/110` in pygame's default font, centered in the strip above the top wall. In the top-left corner it covered a corner opening, where a fox will enter in S3.

### 8. Watch loop and window fitting

One tick per displayed frame, paced by `pygame.time.Clock.tick(30)`. The simulation never reads the wall clock, so a slow frame slows playback without changing the round.

The window scale is computed by a pure function `fit_scale(desktop_w, desktop_h, frame_w, frame_h)`: it reserves 10% of the desktop height for the menu bar and the title bar, takes the largest factor up to 1.0 that fits, and rounds it down to two decimals. The desktop size comes from `pygame.display.get_desktop_sizes()`. Being pure, it is unit-tested with the desktop sizes from the spec.

Alternatives: a resizable or full-screen window. Not needed for a viewer; it can be added later.

### 9. Headless snapshot

`farm snapshot` sets `SDL_VIDEODRIVER=dummy` before initializing pygame, steps the world N ticks without rendering, renders the frame once, and saves it with `pygame.image.save`. It shares `frame.py` with the window, so a snapshot shows exactly what the window would show at that tick. This is also how the implementation is checked visually: render, then look at the PNG.

### 10. Assets

`assets_dir()` resolves `<repository>/assets` from the package location (the package is installed in editable mode by `uv`). The `FARM_ASSETS_DIR` environment variable points it elsewhere; tests use it to simulate a missing file without touching the real assets. Loading checks every required file first and raises one error naming the missing file. `floor_wall_edge.png` is not required: the corners of the fence are openings, so no corner piece is drawn. `Glossy Red Apple Icon.png` is renamed to `apple.png` so file names have no spaces. `preview.png` and `sample.png` stay where they are, unused.

### 11. Testing

- Simulation: plain pytest on `World` and `FarmLayout`, covering every scenario in the `simulation-core`, `farm-layout` and `apple-supply` specs.
- "No pygame" check: a subprocess runs a fresh interpreter that imports `farm.sim`, steps a world, and asserts that `pygame` is not in `sys.modules`. A subprocess is needed because the test process itself may have imported pygame.
- Rendering: smoke tests under `SDL_VIDEODRIVER=dummy`, covering frame size, identical backgrounds for different seeds, apple sprite count, and the HUD string built by a pure function.
- Command line: `farm --help`, `farm watch` without a mode, and `farm snapshot`, run as subprocesses of the installed `farm` script with the dummy video driver; the missing-asset case runs for both `watch` and `snapshot`.

## Risks / Trade-offs

- [pygame-ce has no wheel for the pinned Python] → Check it during setup; fall back to Python 3.13 if needed, and update the PRD.
- [Scaling the 64 px line-art tiles to 50 px blurs them] → Use `smoothscale` and inspect a snapshot. If they look bad, switch to 64 px tiles on a 2176 × 1216 world in a follow-up change; the layout code takes the tile size from config.
- [Rotated fence pieces do not join cleanly] → Inspect a snapshot; the open question below covers the corners.
- [Copying a 2150 × 1200 background every frame is wasteful] → About 10 MB per frame at 30 fps is well within budget here. If profiling says otherwise, draw dirty rectangles instead.
- [The watch window looks soft on Retina laptops] → Accepted; videos render at full resolution.

## Open Questions

Both questions were settled by eye from snapshots during implementation:

- How should the fence end beside each corner opening? **Cut straight.** Each fence segment's band already has a closed outline at both ends, so the wall ends cleanly beside the opening, and the corner piece is not used.
- Is the default decoration density (0.15) pleasant? **Yes.** Plants are spread across the field without crowding it, and their gray line art does not compete with the red apples.
