# Tasks

## 1. Project setup

- [x] 1.1 Create `pyproject.toml` (src layout, `requires-python = ">=3.12,<3.13"`, runtime deps `numpy` and `pygame-ce`, dev group `pytest` and `ruff`, script `farm = "farm.cli:main"`, ruff and pytest settings) and `.python-version` with `3.12`; verify `uv sync` succeeds and `uv run python -c "import numpy, pygame; print(pygame.version.ver)"` prints a pygame-ce version
- [x] 1.2 Create the package skeleton from design §2 (`src/farm/__init__.py`, `config.py`, `sim/`, `render/`, `app.py`, `cli.py` with a minimal `main`) and an empty `tests/` package; verify `uv run farm --help` exits 0 and `uv run ruff check` passes
- [x] 1.3 Rename `assets/Glossy Red Apple Icon.png` to `assets/apple.png`; verify `assets/apple.png` exists and the old name is gone

## 2. Configuration and layout

- [x] 2.1 Implement `config.py` (`FarmConfig` with `WorldConfig`, `AppleConfig`, `RenderConfig`) with PRD §4 defaults and validation in `__post_init__`; verify with tests that the defaults match PRD §4 and that a width not divisible by the tile size, or a courtyard that does not fit, fails with an error naming the parameter
- [x] 2.2 Implement `sim/layout.py` (`FarmLayout`: tile-kind grid, interior rectangle, courtyard rectangle, opening centers); verify with tests for every scenario in `specs/farm-layout/spec.md`

## 3. Simulation core and apples

- [x] 3.1 Implement `sim/world.py` (`World` with tick clock, `SeedSequence` split into named streams, fixed-capacity apple arrays); verify with tests that 30 steps give tick 30 and 1.0 s and that pauses between steps do not change the state
- [x] 3.2 Implement apple spawning (initial apples, one every spawn interval on ticks 4, 8, …, cap, placement at least one radius inside the fence); verify with tests for the initial count, the placement bounds, the counts after 3, 60 and 300 steps, and the cap
- [x] 3.3 Implement apple removal; verify with tests for "Removal frees room" and "Skipped spawns are not queued"
- [x] 3.4 Add determinism and configuration tests (same seed identical for 300 ticks, different seeds give different initial apples, an apple cap of 10 is never exceeded); verify they pass
- [x] 3.5 Add the subprocess test that a fresh interpreter can import `farm.sim`, step a world 100 times, and never import pygame; verify it passes

## 4. Rendering

- [x] 4.1 Implement `render/assets.py` (resolve `assets/`, check that every required file exists, load and scale tiles to 50 px and the apple to about 2.2 × its radius); verify with a test that a missing file raises an error naming it
- [x] 4.2 Implement `render/background.py` (grass with random rotations, decoration layer, courtyard, fence with open corners, all from the decoration seed); verify with a dummy-driver test that the background is 2150 × 1200 and pixel-identical for two different round seeds
- [x] 4.3 Implement `render/frame.py` (copy background, draw apples, draw HUD; a pure `hud_text` function; apple drawing returns the rectangles it drew); verify with tests that `hud_text` gives `tick 60 · 2.0 s · apples 85/110` for that state and that a frame of a 70-apple world draws 70 apple sprites centered on the apple positions

## 5. Command line and application

- [x] 5.1 Implement the pure `fit_scale` function in `app.py`; verify with tests that a 5120 × 1440 desktop gives a 2150 × 1200 window and a 1512 × 982 desktop gives a window with the frame's aspect ratio that fits with 10% of the height left free
- [x] 5.2 Implement `farm snapshot --empty --ticks N --out FILE [--seed N]` with the dummy video driver; verify with a subprocess test that it exits 0 and writes a 2150 × 1200 PNG
- [x] 5.3 Implement `farm watch --empty [--seed N] [--scale S]` (modes in a required group, window fitted with `fit_scale`, 30 ticks per second, Esc or window close quits); verify with tests that `farm --help` lists `watch` and `snapshot`, that `farm watch` without a mode exits non-zero and names `--empty`, and that a missing `assets/apple.png` makes both `farm watch --empty` and `farm snapshot --empty` exit non-zero naming the file
- [x] 5.4 Write `README.md` with setup (`uv sync`), `uv run farm watch --empty`, `uv run farm snapshot --empty ...` and `uv run pytest`; verify each documented command runs as written

## 6. Integration checks

- [x] 6.1 Render snapshots at ticks 0 and 300 and inspect them: fence with four open corners, centered courtyard, decoration present, apples inside the fence, HUD reading `apples 110/110` at tick 300; settle the two open questions in `design.md` by eye and record the choices there
- [x] 6.2 Run `uv run farm watch --empty` and confirm with the user that the window fits the screen and apples appear up to the cap
- [x] 6.3 Run `uv run pytest`, `uv run ruff check` and `uv run ruff format --check`; verify all pass

## Workflow follow-up

- Commit only when the user asks.
- Archive the change with `/openspec-archive-change` after the user has reviewed the result.
