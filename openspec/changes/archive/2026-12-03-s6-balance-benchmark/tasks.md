# Tasks

## 1. Generations kept as levels

- [x] 1.1 Add `Run.available_generations()` and make `Run.generation(g)` fall back to the first level file that holds generation g (design §5); verify that "Loading a saved generation" still passes, and with new tests for "A generation kept only as a level" (4 generations, levels 0, 1, 1, 3, 3, `generations/` deleted: generations 0, 1 and 3 available, generation 3 identical to before the deletion) and "A generation kept nowhere"
- [x] 1.2 Make `replay.generation` use the available generations for `last` and for its error, listed compactly (`0 to 49`, or `0, 18, 25, 40, 49` with gaps) (design §5); verify with tests for "A run without its generation files" (same genomes, elites and round as before the deletion), "Generation not saved" (still names the range), "Generation not kept" (lists the level generations), and that every existing test in `tests/test_replay.py` passes

## 2. Evaluation

- [x] 2.1 Create `src/farm/evaluation.py` with `EVAL_SALT` and `eval_seed(k)` (design §1); verify with tests for "Same rounds for every run", "More seeds extend the list" and "Not a training round" (the 10 default seeds against the round seeds of generations 0 to 299 of run seed 0)
- [x] 2.2 Add `evaluate_run(run, generations, seeds)` and the per-species summary (mean lifetime, its standard deviation across seeds, apples, caught, starved, alive at the end, round length) (design §2 and §3); verify with tests on a small run for "Metrics from the rounds played" (2 seeds, values recomputed from `play_round`), "Same round as a replay" (the first evaluation round of generation G equals `replay.generation(run, G, seed=eval_seed(0))` played headless), "A run trained with other parameters" (3 foxes), and a generation read from a level file
- [x] 2.3 Add the improvement and the criterion line, the printed table and the CSV writer (design §3); verify with tests for "A species that meets the criterion" (12.0 s → 39.0 s gives ×3.25, met), "A species that misses it" (names the bird), "One generation" (no improvement lines), "Writing the evaluation" (header and 6 rows matching the printed values) and "Same evaluation twice" (byte-identical files)
- [x] 2.4 Add `farm eval --run DIR [--gens LIST] [--seeds N] [--out FILE]` to `cli.py`, checking every generation before playing any round and never loading pygame; verify with subprocess tests for "Evaluating the first and the last generation" (`--seeds 2`), "Generation not available", "No seeds", a directory that is not a run, the no-pygame check extended to `farm eval`, and "Help lists the subcommands" with `eval`
- [x] 2.5 Document `farm eval` in `README.md` (what it plays, the columns, the criterion line, `--out`) and PRD §8.4; verify each documented command runs as written against a small run

## 3. Training with other parameters

- [x] 3.1 Add `with_overrides(config, overrides)` to `config.py` (design §4); verify with unit tests for two overrides, the same parameter twice (last wins), a species parameter by name, an integer given `2.5`, a float given `3`, a boolean, a rejected value (`foxes.count=-1`), an unknown parameter and an unknown species, each error naming the parameter
- [x] 3.2 Add the repeatable `--set PARAM=VALUE` to `farm train`, turning errors into usage errors before the run directory is created; verify with subprocess tests for "Overriding two parameters" (`config.json` values, other parameters at their defaults, and a replay of generation 0 having 3 foxes), "The same parameter twice", "Unknown parameter" (no run directory created), "Value of the wrong type", "Value the configuration rejects", "Unknown species" and a `--set` without `=`
- [x] 3.3 Document `--set` in `README.md` and PRD §7, with an example of a species parameter; verify the documented commands run as written

## 4. Tuning

- [x] 4.1 Evaluate the S4 run with `uv run farm eval --run runs/20261202-190544_s4-check` and replace row 0 of the tuning log in `design.md` with its numbers; verify the row shows the evaluation seeds' result for generations 0 and 49
- [x] 4.2 Screen candidate configurations with levers 1 to 5 (design §6): 100 generations each with `--set`, run seed 0, into `runs/tuning/`, up to 6 at a time with single-threaded numpy, each measured with `farm eval`; verify that every experiment has a row in the tuning log, and that a candidate meets ×3 for every species or is clearly heading there, or else stop and report to the user (stop rule)
- [x] 4.3 Decide rounds per generation (lever 6) and the fox turn-rate limit (lever 7) by experiment, recording the evidence in the tuning log and the decisions in design §7; if the turn limit is adopted, add `foxes.max_turn` (no limit by default), its requirement in a `foxes` delta and its tests; verify the decisions are written down with the rows that support them
- [x] 4.4 Confirm the chosen configuration: 300 generations with run seeds 0 and 1, each evaluated; take snapshots of the last generation at ticks 300, 900 and 1800 and look at them; verify that both runs meet ×3 for every species (aiming for ×3.3 on the weakest), that one round of an evolved generation stays within 3 s, and that the snapshots show critters near apples and away from foxes, with every number in the tuning log

## 5. Tuned defaults

- [x] 5.1 Set the accepted values as the defaults in `src/farm/config.py` (design §8) and update the tests that assert default values; verify `uv run pytest` passes and that a 1-generation `farm train` without `--set` writes those values to `config.json`
- [x] 5.2 Write MODIFIED deltas for every capability whose stated defaults changed (`round-lifecycle` and whichever of `critters`, `foxes`, `apple-supply`, `genetic-algorithm` and `evolution-loop` changed), copying each requirement block whole with the new values; verify `openspec validate s6-balance-benchmark --strict` passes
- [x] 5.3 Update the PRD: §4 tables and §4.5 tick cap, §6.2 if the genetic algorithm changed, and §13 turned into the decisions with their reasons (design §7); verify every value in the PRD tables matches `src/farm/config.py`

## 6. Reference run

- [x] 6.1 Train the reference run with the new defaults (`uv run farm train --generations 300 --name reference --seed S`, with S a confirmation seed that passed) and evaluate it with `--out` into its directory; verify the criterion line says it is met for every species, and record the result and the training time (total and per round) in the tuning log
- [x] 6.2 Copy `config.json`, `metrics.csv`, `best.npz`, `eval.csv` and `levels/` into `reference/` (design §9); verify that `farm snapshot --run reference` works with `--best`, `--level dumb`, `--gen 0` and `--gen last`, and that `farm eval --run reference --out <tmp>/eval.csv` is byte-identical to `reference/eval.csv` ("Evaluating the reference run")
- [x] 6.3 Add `tests/test_reference.py` (design §10) for "Files of the reference run", "Same configuration as the defaults", "Every species lives 3 times longer" (from `eval.csv`) and "The best level still replays"; verify they pass
- [x] 6.4 Document the reference run: `README.md` (current state S6, what `reference/` holds, its evaluation numbers, how to watch it, how to train it again), PRD §7 (`reference/`) and §11 (the measured result), and `docs/SLICES.md` (S6 deliverables with `--set` and `reference/`); verify the documented commands run as written

## 7. Integration checks

- [x] 7.1 Ask the user to run `uv run farm watch --run reference --level best`, then `--level dumb`, then `--best`; verify the user confirms that critters in the `best` level go for apples and turn away from foxes, unlike in `dumb` (criterion S2)
- [x] 7.2 Run `uv run pytest`, `uv run ruff check`, `uv run ruff format --check` and `openspec validate s6-balance-benchmark --strict`; verify all pass

## 8. New foxes during the round (the user's decision, design §7)

- [x] 8.1 Add `foxes.new_fox_every_s` (20 s by default, none turns it off) and fox arrivals in `Foxes.hunt`, loading a saved `foxes` section without the parameter as none; verify with tests for "The first new fox", "Walking in", "Openings in turn", "No new foxes", "No foxes, no new foxes", "A run saved before new foxes", the default value and `--set foxes.new_fox_every_s=none`
- [x] 8.2 Add "New foxes" and "No new foxes" to the `foxes` delta and the new default to "Fox parameters"; document new foxes in the PRD (§4.4, §4.5, §13), the README and design §7 and §8; verify `openspec validate s6-balance-benchmark --strict` passes
- [x] 8.3 Train the reference run again with the new defaults (tasks 6.1 and 6.2), then update its numbers in the tuning log, PRD §11 and the README; verify that `tests/test_reference.py` passes and that the criterion line says it is met for every species, or else report to the user. Task 7.1 is done on this new reference run

## Workflow follow-up

- Commit only when the user asks.
- Archive the change with `/openspec-archive-change` after the user has reviewed the result.
