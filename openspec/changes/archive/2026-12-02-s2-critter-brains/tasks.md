# Tasks

## 1. Configuration

- [x] 1.1 Add `SpeciesConfig`, `CritterConfig` and `BrainConfig` to `config.py` with the PRD §4.3 and §5 defaults (design §13), and add `critters` and `brain` to `FarmConfig`; verify with tests that the defaults match the "Three species" scenario, that a species with speed 0 fails with an error naming the species and `speed`, and that the existing config tests still pass
- [x] 1.2 Add the pure courtyard grid-shape function to `config.py` and the `FarmConfig` check that the critters fit in the courtyard (design §6); verify with tests that the default config gives a 13 × 10 grid and that 400 critters per species fails with "critters do not fit in the courtyard"

## 2. Brain

- [x] 2.1 Create `src/farm/neuro/__init__.py` and `neuro/brain.py` with `Architecture`, `Weights`, `unflatten` and `flatten` (design §2); verify with tests for genome sizes 306 and 154, the "First gene" and "First output bias" layout scenarios, and the exact round trip of 120 random genomes
- [x] 2.2 Implement the batched `forward` pass with `einsum`; verify with tests for the all-zero genome, output biases only, one path through the network, batch shapes (120 × 16 → 120 × 2), and batch equals one at a time
- [x] 2.3 Implement `random_genomes(arch, count, rng, std)` (design §3); verify with tests that 120 default genomes have a mean within 0.02 of 0 and a standard deviation within 0.02 of 0.5, are `float32`, and repeat for the same seed and differ for another
- [x] 2.4 Add the subprocess test that a fresh interpreter imports `farm.neuro.brain`, draws genomes and runs a forward pass without loading `farm.sim`, `farm.config` or pygame; verify it passes

## 3. Critters in the simulation

- [x] 3.1 Create `sim/critters.py` with the critter arrays (design §5), the jittered-grid spawn from a `"critters"` stream appended to `_STREAMS` (design §6), and the random-genomes helper for `--random` (design §4); extend `World(config, seed, genomes=None)` to validate genomes per species and spawn critters; verify with tests for "Full population", "Wrong number of genomes", "No genomes" (all S1 world tests still pass unchanged), the spawn area and 28-unit spacing, species mixed on both sides of the courtyard, spawn following the seed, and identical tick-0 apples with and without critters
- [x] 3.2 Implement `sim/senses.py` with the `sense` function (design §7), taking an empty fox array for now; verify with tests for every scenario in `specs/critter-senses/spec.md`: input layout, apple ahead, left, behind, same view elsewhere, absent targets, nearest of two apples, no foxes, both fence scenes, nearest neighbor of another species, dead critters ignored, and the energy input
- [x] 3.3 Implement turning, moving and clamping inside the fence (design §8); verify with tests, using genomes whose only non-zero genes are output biases, for "Outputs of zero", "Full turn", "Speed follows the species" and "Driving into the fence"
- [x] 3.4 Implement the soft-collision pass with the coincident-center fallback and a second clamp (design §8); verify with tests for two overlapping critters, critters at the same point (separated, same result twice), the crowd of 20 spreading out within 30 passes, and dead critters not blocking
- [x] 3.5 Implement eating with the nearest-wins resolution (design §9) and `World.remove_apples`; verify with tests for touching, not touching (25 units), full reserve, the capped gain, two critters for one apple, and one critter touching two apples
- [x] 3.6 Implement energy drain, starvation and death records, and wire every step into `World.step` in the order of design §10; verify with tests that birds, rabbits and mice that never eat starve at ticks 300, 600 and 1050, "Eating just in time", "After starving" (dead critter neither moves nor is sensed), and both per-critter record scenarios
- [x] 3.7 Extend the determinism and headless tests: two worlds with the same seed and 40 genomes per species are identical for 300 ticks, and the fresh-interpreter test steps a world with 120 random critters 100 times without loading pygame; verify both pass
- [x] 3.8 Time a 2700-tick headless run with 120 random critters and record the result in `design.md` under Risks; verify the number is recorded and is under 3 s, or that the overrun is written down for S4

## 4. Rendering

- [x] 4.1 Make `bird.png`, `rabbit.png` and `mouse.png` required assets, loaded with `fit_sprite` into a square of the body diameter (design §11); verify with tests that each sprite fits 28 × 28 and touches two opposite sides, and that a missing `mouse.png` raises an error naming it
- [x] 4.2 Draw living critters as upright sprites with a heading marker, above the apples, skipping dead critters; verify with tests that a world with 5 dead critters out of 120 draws 115 sprites centered on the living critters, and that a critter standing on an apple covers the apple's center pixel
- [x] 4.3 Draw the energy gauges as small translucent bars (design §11), behind a `show_gauges` flag that defaults to on; verify with a pixel test that a full critter's gauge is filled and green and a quarter-full critter's gauge is filled to a quarter and closer to red than to green, and that turning the flag off leaves those pixels unchanged from the frame without gauges
- [x] 4.4 Extend `hud_text` with the per-species alive counts; verify with tests that it reads `tick 60 · 2.0 s · apples 85/110 · bird 40 · rabbit 38 · mouse 40` with critters and is unchanged without them

## 5. Command line and application

- [x] 5.1 Add `--random` to the mode group of `watch` and `snapshot`, and replace `app.watch_empty` and `app.snapshot_empty` with `app.watch` and `app.snapshot` that build the world for the mode (design §12); verify with subprocess tests that `farm snapshot --random --ticks 90 --out frame.png` writes a 2150 × 1200 PNG without a window, that two such snapshots with the same seed are pixel-identical, that `farm watch` without a mode names `--empty` and `--random`, that a missing `mouse.png` makes `farm watch --random` exit non-zero naming it, and that every S1 command test still passes
- [x] 5.2 Move the watch loop's event handling into a function that handles Esc, window close and `g` (toggling `show_gauges`); verify with a dummy-driver test that posting `g` twice hides and then shows the gauges, and that Esc still quits
- [x] 5.3 Update `README.md`: current state S2, `uv run farm watch --random`, `uv run farm snapshot --random ...`, the `g` key, and `src/farm/neuro/` in the code layout table; verify each documented command runs as written

## 6. Integration checks

- [x] 6.1 Render `--random` snapshots at ticks 0, 90 and 600 and inspect them: species mixed in the courtyard without overlaps at tick 0, critters spread out and bumping at tick 90, many starved at 600, gauges colored by energy, heading markers visible, HUD counts per species; settle the open questions in `design.md` by eye and record the choices there
- [x] 6.2 Run `uv run farm watch --random` and confirm with the user that 120 critters of 3 species move in varied ways, bump instead of overlapping, some eat and most starve, and that `g` toggles the gauges
- [x] 6.3 Run `uv run pytest`, `uv run ruff check` and `uv run ruff format --check`; verify all pass

## Workflow follow-up

- Commit only when the user asks.
- Archive the change with `/openspec-archive-change` after the user has reviewed the result.
