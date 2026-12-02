# Tasks

## 1. Configuration

- [x] 1.1 Add `FoxConfig` and `RoundConfig` to `config.py` with the defaults and checks of design §2, and add `foxes` and `round` to `FarmConfig`; verify with tests for the "Default foxes" scenario, the defaults 2700 and 2, the tick conversions 90 and 30, and that a fox speed of 0 and a negative `end_alive` each fail with an error naming the parameter

## 2. Shared rules and deaths

- [x] 2.1 Extract `nearest_pairs` from `eat()` in `sim/critters.py` (design §5) and make `eat()` call it; verify that every S2 eating test passes unchanged, plus direct tests of `nearest_pairs` for two seekers and one target, one seeker and two targets, out of reach, and equal distances going to the lower seeker row
- [x] 2.2 Add `DeathCause.CAUGHT` and `Critters.kill(rows, tick, cause)`, and make `drain()` use it (design §6); verify with tests for the "Record of a caught critter" scenario and that the S2 starvation tests still pass
- [x] 2.3 Update the S2 tests that assume a farm without foxes or a world that never ends (design, Migration Plan): `small_config` and the no-apples starvation configs in `test_critters.py` set `FoxConfig(count=0)` and `RoundConfig(end_alive=0)`, and the "farm without foxes" sensing check uses a zero-fox configuration; verify that `uv run pytest` passes with these configs before foxes join the tick

## 3. Foxes

- [x] 3.1 Create `sim/foxes.py` with the `Foxes` arrays, openings assigned round-robin, entry points by clipping and fox bounds (design §3); add foxes to `World` (none without genomes); verify with tests for "Foxes at the openings", a fifth fox at the top-left opening, entry points (70, 70), (2080, 70), (70, 1130) and (2080, 1130), "No foxes" (zero rows) and "The empty farm"
- [x] 3.2 Implement the move-toward-a-point helper, walking in and chasing (design §4); verify with function tests for "Nearest critter" (fox at (1005, 600) after one tick), dead critters ignored, equal distances going to the lower genome row, "No critters left", a fox clipped to its bounds when its target stands against the fence, and arrival marking the fox inside
- [x] 3.3 Implement `catch()` on top of `nearest_pairs` (design §5); verify with function tests for "Touching a critter" (30 units), "Out of reach" (35 units), "Two critters within reach" and "Two foxes, one critter", including that the losing fox does not start resting
- [x] 3.4 Wire the fox phase into `World.step()` in the order of the `round-lifecycle` spec, with the grace period and the rest bookkeeping (design §4), and pass the real fox positions to `sense()` in place of `NO_FOXES` (design §7); verify with world tests for "Grace period", "End of the grace period", "Walking in" (at (70, 70) on tick 103), "Cornering a critter" (caught when the fox reaches x = 95), both "Resting after a catch" scenarios, "Caught before eating", "Caught before starving", "Eating just in time", "Pushed against the fence", "Two overlapping foxes" and "Chasing the same critter" (at least 39 units apart after every tick for 60 ticks)
- [x] 3.5 Add the sensing tests for the fox inputs: "Two nearest of four foxes", "Foxes waiting in the openings" at tick 0, "A single fox", and "Farm without foxes"; verify they pass

## 4. The round

- [x] 4.1 Add `EndReason`, `end_tick`, `end_reason`, `round_over` and `RoundOverError` to `World`, with the end check at creation and after every step (design §8); verify with tests for "One species still has three", "Every species down to two", "A species dying out does not end the round", "Small populations" (over at tick 0), "The empty farm never ends" (3000 steps), "Reaching the cap" with a small `max_ticks` and critters that cannot die, the species reason winning when both hold at once, and "Stepping a finished round" (error, tick and critter state unchanged)
- [x] 4.2 Create `sim/round.py` with `Outcome`, `RoundResult`, `round_result(world)` and `play_round(config, seed, genomes)` (design §9); verify with tests for "Results of a finished round", "Results in genome order" (120 results, species blocks, `of_species` slices), `Outcome` values equal to `DeathCause`, an error for an unfinished world, and "A generation-0 round" with the default configuration
- [x] 4.3 Extend the determinism and headless tests: two worlds with the same seed and genomes have identical critter and fox state for 300 ticks, "Same seed, same results" for two `play_round` calls, and the fresh-interpreter test plays a whole round with `play_round` without loading pygame; verify all pass
- [x] 4.4 Time `play_round` for a default generation-0 round over 5 seeds and record the time per round in `design.md` under Risks; verify the number is recorded and is under 3 s, or that the overrun is written down for S4

## 5. Rendering

- [x] 5.1 Make `fox.png` a required asset fitted to the fox diameter (design §11); verify with tests for "Fox sprite size" (fits 40 × 40, touches two opposite sides) and that a missing `fox.png` raises an error naming it
- [x] 5.2 Draw the foxes above the critters and below the gauges; verify with tests for "Foxes at the start" (4 sprites centered on the openings at tick 0) and "Foxes above critters" (a fox overlapping a critter covers the critter's pixels at the fox's center), and that the opaque-frame test still passes with foxes on screen
- [x] 5.3 Extend `hud_text` with the death counts and the end state (design §11); verify with tests for "HUD with critters" (`... · mouse 40 · starved 1 · caught 1`), "HUD at the end of the round" for both reasons, and that the empty farm's HUD is unchanged

## 6. Command line and application

- [x] 6.1 Make `app.watch` stop stepping once the round is over while still drawing frames and handling events, and make `app.snapshot` stop at the end of the round (design §11); verify with tests that a dummy-driver watch on a world whose round is over keeps the tick unchanged across frames and still quits on Esc, that `farm snapshot --random --ticks 5000 --out frame.png` exits 0 with a 2150 × 1200 PNG of the final tick, and that the S2 snapshot and watch tests still pass
- [x] 6.2 Update `README.md`: current state S3, foxes and the round in the `--random` description, the HUD fields, and `sim/foxes.py` and `sim/round.py` in the code layout; verify each documented command runs as written

## 7. Integration checks

- [x] 7.1 Play default generation-0 rounds for 5 seeds with `play_round` and record in `design.md` (Open Questions) the end tick, the end reason, and deaths by starvation and by fox for each; verify the numbers are recorded
- [x] 7.2 Render `--random` snapshots at ticks 0, 90, 120 and 600, and one past the end of the round, and inspect them: foxes waiting in the four openings at 0 and 90, foxes inside and chasing at 120, fewer critters and both causes in the HUD at 600, and "round over" with its reason on the last frame
- [x] 7.3 Run `uv run farm watch --random` and confirm with the user that the foxes wait in the corners for 3 s, walk in, chase and catch critters, pause after each catch and do not merge into one pack, and that the window freezes on the last frame with the HUD saying the round is over
- [x] 7.4 Run `uv run pytest`, `uv run ruff check` and `uv run ruff format --check`; verify all pass

## Workflow follow-up

- Commit only when the user asks.
- Archive the change with `/openspec-archive-change` after the user has reviewed the result.
