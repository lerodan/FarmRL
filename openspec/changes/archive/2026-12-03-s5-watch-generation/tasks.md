# Tasks

## 1. Sensed targets

- [x] 1.1 Split `sim/senses.py` into `find_targets(...) -> Targets` and the encoding, with `sense` keeping its signature and values (design §7); verify that every existing test in `tests/test_senses.py` passes unchanged
- [x] 1.2 Add `World.sensed_targets(row)` returning the point of each target or None (design §7); verify with tests for "Points of a hand-placed scene", "Absent targets have no point" and "Targets match the inputs" (a default world with random brains after 300 ticks, every living critter)

## 2. The elites' ranking

- [x] 2.1 Add `breeding_rng` and `ranking` to `evolution.py` and make `breed` use `breeding_rng` (design §4); verify that the existing evolution and run tests still pass, and with new tests on a small run of 3 generations that the top 2 of `ranking` for generation 1 equal the first 2 genomes of each species in generation 2, and that those for generation 2 equal `best.npz`

## 3. Skill levels

- [x] 3.1 Create `src/farm/levels.py` with `LEVELS` and `choose_levels(mean_fitness)`: centered moving average of ±4 generations, per-species progress, species without gain left out, first generation reaching 0.25, 0.5 and 0.75, and the time-fraction fallback (design §2); verify with unit tests for "A run of one generation", "Ends of a run", "Learning that levels off" (levels 0, 8, 15, 23, 50), "A species that does not learn" and "Flat run" (levels 0, 10, 20, 30, 40)
- [x] 3.2 Add `Run.mean_fitness()` (from `metrics.csv`), `load_generation_file(path)`, `Run.level(name)`, and `write_levels(run, generations)`, which checks every generation is saved before copying any file to `levels/<k>_<name>.npz` through a temporary name (design §3); verify with tests that a level file loads with the same generation number, genomes, fitness, round seeds and round results as its generation file, that a level still loads after `generations/` is deleted, and that a missing generation raises an error naming it while existing level files stay byte-identical
- [x] 3.3 Make `train` write the levels and report the levels line when it ends, and also after an interruption with at least one finished generation (design §3); verify with tests for "A level is a copy of its generation" (3 generations, `5_best.npz` equals `gen_0002.npz`), "Levels of an interrupted run" (interrupted in generation 5, `5_best.npz` holds generation 4), "Same seed, same run" extended to the level files, and update `test_training_a_few_generations` for "A new run" (the five level files) and "Training a few generations" (the levels line before the time per round)
- [x] 3.4 Add `farm levels --run DIR [--gens A,B,C,D,E]` to `cli.py`, accepting `last`, printing the levels line and never loading pygame (design §10); verify with subprocess tests for "Levels for a run trained before levels existed" (a run whose `levels/` was deleted), "Picking the levels by hand" with `last`, "A generation that is not saved" (non-zero exit, error names it, level files unchanged), a malformed `--gens` as a usage error, and the no-pygame check extended to `farm levels`
- [x] 3.5 Document the levels: the run directory layout in `README.md` and PRD §7 gains `levels/`, and `README.md` explains the five levels, the rule that picks them and `farm levels` with `--gens`; verify each documented command runs as written against a small run

## 4. Replays

- [x] 4.1 Create `src/farm/replay.py` with `Replay`, `empty`, `random_brains`, `generation` (with `last`) and `level`, reading the run's configuration and default seeds, with `elite` and `rank` from `ranking`, and with `ReplayError` for a missing `config.json`, an unsaved generation and missing levels (design §5); verify with headless tests on the small configuration for "Run trained with other parameters" (3 foxes), "Same deaths at the same ticks", "The last generation", "A level reproduces its generation" (with `generations/` deleted), "Another round for the same brains", "Elites play again in the next generation", "Elites of the last generation", "Top elite first", and each error message
- [x] 4.2 Add `best_mix` (design §6); verify with tests for "Eight from each level" (default configuration per species: 8 per level, `best`'s elites plus 6 distinct others of that generation, identified by matching genomes against the level files), "Same mix every time", "Only the best elites are elites" (equal to `best.npz`, first in rank order), the small configuration taking 2 per level, and the default seed being the `best` level's first round seed
- [x] 4.3 Add `highlight_row(world, replay, species)` (design §5); verify with tests that it returns the top elite at tick 0, the next living critter in rank order after the top elite is killed, genome order with `--random`, and None when the species is wiped out or the highlight is off
- [x] 4.4 Extend the headless subprocess check so building and playing every kind of replay loads neither pygame nor `farm.render`; verify it passes

## 5. Drawing

- [x] 5.1 Add `Overlay` and `FrameRenderer.render(world, overlay=None)`, keeping the frame identical without an overlay (design §8); verify that every existing test in `tests/test_render.py` passes unchanged
- [x] 5.2 Draw the stars over living elites, above the gauge's slot whether gauges are shown or not, after the gauges (design §8); verify with tests for "Elites of a generation" (6 star rectangles at tick 0, each centered above an elite), "A dead elite", "Random brains" (no stars), a star at the same place with gauges hidden, and "Stars on top" (a pixel of the star over a fox keeps the star's color)
- [x] 5.3 Draw the highlight ring and the sensor lines from `World.sensed_targets`, one color per kind of target (design §8); verify with tests for "Lines to every target" (the hand-placed scene: 5 segments ending at the apple, both foxes, (1000, 1150) and the neighbor) and "No apples on the field" (4 segments, none to an apple)
- [x] 5.4 Extend `hud_text` with the label, `paused` and the speed (design §8); verify with tests for "HUD of a level", "HUD at normal playback", `best mix`, and the existing HUD tests passing unchanged

## 6. Watching and snapshots

- [x] 6.1 Add `Playback` with `frame_plan`, and extend `handle_events` with space, `+`/`=`/keypad `+`, `-`/keypad `-`, `h` and `r` (design §9); verify with posted-event tests for "Pausing and resuming", "Faster" (×4 gives 4 ticks per frame at 30 fps), "Limits" (×0.25 gives 1 tick per frame at 7.5 fps, and ×8 is the top), `+` by unicode only, "Cycling the species", `g` and `h` taking effect while paused, and the updated `g` and Esc tests
- [x] 6.2 Rewrite the `watch` loop and `snapshot` around a `Replay` and `Playback`: ticks per frame, pause, restart with `replay.new_world()`, the highlight from `highlight_row` and the overlay on every frame (design §9); verify with tests for "Same round at every speed" (a replay stepped in chunks of 1 and of 8 has the same positions, energy and deaths at every common tick, and the same end tick), "Restarting a replay" (a world restarted after tick 900 matches a new world tick by tick), a restart after the end of the round, and the subprocess `WATCH_SCRIPT` test updated to drive the new loop
- [x] 6.3 Add `--run`, `--gen`, `--level`, `--best` and the per-mode `--seed` default to `watch` and `snapshot`, printing replay errors before any window opens, and list the keys in the watch help (design §10); verify with subprocess tests for "Missing mode" (names `--empty`, `--random` and `--run`), "Run without a generation", "Generation without a run", "Unknown level", "Not a run directory", "Generation not saved", "Levels not written", "Snapshot of a generation" (2150 × 1200), a snapshot of `--level ok` and of `--best`, and "Help lists the subcommands" with `levels`
- [x] 6.4 Document watching a run: `README.md` (current state S5; `--gen`, `--level`, `--best`, `--seed`; stars, highlight and sensor lines; every key; `replay.py` and `levels.py` in the code layout), PRD §8.3 and §8.4 (stars, the highlight cycle, `--level`, the best mix), and `docs/SLICES.md` (S5 deliverables with the levels and the best mix; S6 keeps the reference run's `levels/` and `config.json` with `best.npz` and `metrics.csv`); verify each documented command runs as written

## 7. Integration checks

- [x] 7.1 Run `uv run farm levels --run runs/20261202-190544_s4-check`; verify it prints the levels 0, 18, 25, 40, 49 (as computed while planning) or record in `design.md` why they differ
- [x] 7.2 On the S4 run, replay generation 0 and generation 49 headless with their saved seeds and record in `design.md`, per species, the critters alive at ticks 300, 900 and 1500 and the apples eaten; take snapshots of both at ticks 300 and 900 (`farm snapshot --run ... --gen 0|last`) and look at them; verify the replays match the saved results, and that the numbers and pictures show a clear difference in behavior, or pause and discuss with the user
- [x] 7.3 Ask the user to run `uv run farm watch --run runs/20261202-190544_s4-check --gen 0`, then `--gen last`, then `--best`, trying space, `+`, `-`, `r`, `h` and `g`; verify the user confirms the difference between generations is visible, the stars mark the elites, and the keys work
- [x] 7.4 Run `uv run pytest`, `uv run ruff check` and `uv run ruff format --check`; verify all pass

## Workflow follow-up

- Commit only when the user asks.
- Archive the change with `/openspec-archive-change` after the user has reviewed the result.
