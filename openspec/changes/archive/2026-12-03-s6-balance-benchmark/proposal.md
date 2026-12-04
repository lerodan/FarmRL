# Proposal

## Why

The POC must show that evolution works: PRD success criterion S1 asks that, on 10 fixed evaluation seeds, the final generation's mean lifetime be at least 3× that of generation 0 for every species. The starting defaults are far from it. Evaluating the S4 run (50 generations) on 10 fresh seeds gives ×1.25 for birds, ×1.32 for rabbits and ×1.96 for mice. The mouse cannot even get there: generation 0 already lives 27 s on average, and the round's 90 s tick cap allows at most ×3.3, with nearly every mouse surviving to the end.

Nothing in the project can measure the criterion, train with other parameters without editing code, or keep a trained run in the repository (`runs/` is git-ignored). Slices S7 to S9 (brain view, videos and charts, presentation) all need one tuned reference run to work from.

## What Changes

- **`farm eval`.** `farm eval --run <dir> --gens 0,last --seeds 10` plays each listed generation alone on the farm, one round per evaluation seed, with the run's configuration. It prints, per species and generation, the mean lifetime (and its spread across seeds), apples eaten, deaths by fox and by starvation, and survivors at the end of the round. It then prints the improvement of each species (last listed generation over the first) and whether criterion S1 (×3) is met. Evaluation seeds come from their own fixed stream: every run and every generation is measured on the same rounds, never on a training round. `--out` writes the table as CSV.
- **`farm train --set PARAM=VALUE`.** Any configuration parameter can be overridden for one run, for example `--set foxes.speed=4.5` or `--set critters.species.mouse.max_energy_s=20`; the option repeats. Invalid names and values are usage errors. The run's `config.json` records the values used, so replays and evaluations of the run use them too.
- **Generations kept only as levels.** A run whose `generations/` folder is gone can still read the generations its skill levels hold, by number: `farm eval --gens 0,last` and `farm watch --gen 0` work on it.
- **Tuning.** Experiments with `farm train --set` and `farm eval` until the criterion is met for every species, recorded in the design: what was tried, with the numbers. The levers are the ones the PRD gives S6: species trade-offs, fox count and speed, apple supply, genetic-algorithm settings, rounds per generation, and the round's tick cap, which may rise up to 5400 ticks (3 minutes). A fox turn-rate limit (PRD open question) is added only if critters cannot learn to escape without it. The tuned values become the defaults in `src/farm/config.py`, the PRD and the specs.
- **Open questions decided.** Difficulty stays fixed over generations; the fox turn limit and rounds per generation are decided by the experiments, and the PRD records each decision with its reason.
- **The reference run.** One run of about 300 generations, trained with the tuned defaults and no overrides. Its `config.json`, `metrics.csv`, `best.npz`, `levels/` and `eval.csv` are kept in the repository in `reference/`, so the presentation can be rebuilt without retraining: `farm watch --run reference --best` and `farm eval --run reference` work from a fresh clone. Tests check that `reference/` still matches the code: its configuration equals the defaults, its `best` level replays to its saved results, and its evaluation meets the criterion.

## Capabilities

### New Capabilities

- `run-evaluation`: the `farm eval` command: evaluation seeds, what it plays, the metrics per species and generation, the improvement and criterion line, the CSV output, and its errors.
- `reference-run`: the reference run kept in `reference/`: what it holds, how it was produced, and the success criteria it meets (S1 measured, S2 confirmed by watching).

### Modified Capabilities

- `evolution-loop`: `farm train` takes `--set PARAM=VALUE` overrides.
- `training-runs`: a generation that is kept only as a level file can be read by its number.
- `generation-replay`: `--gen N` replays a generation kept only as a level, and the error for a missing generation lists the generations available.
- `farm-viewer`: the help lists the `eval` subcommand; a snapshot past the end of a round allows for the new tick cap.
- `foxes`: an optional turn-rate limit, `foxes.max_turn`, off by default, kept so the tuning experiments can be run again.

Tuning also changed default values that existing specs state, so these deltas carry the new values:

- `round-lifecycle`: the tick cap, 5400 ticks (180 s) instead of 2700.
- `apple-supply`: one apple every tick instead of every 4, up to 200 instead of 110.
- `critters`: the bird gets 6 s per apple instead of 4, and a 15 s reserve instead of 10.
- `foxes`: speed 4.5 instead of 5.0.

The genetic algorithm and the rounds per generation keep their values.

## Impact

- New code: `src/farm/evaluation.py` (evaluation seeds, playing and summarizing an evaluation; numpy only), `--set` parsing (`src/farm/config.py` or `cli.py`), plus tests.
- Changed code: `runs.py` (reading a generation from the level files), `replay.py` (available generations), `cli.py` (`eval` subcommand, `train --set`), `config.py` (tuned defaults), tests that assert default values.
- New directory `reference/` in the repository (about 1 MB: five level files, `best.npz`, `metrics.csv`, `config.json`, `eval.csv`).
- Docs: PRD §4 tables (tuned values), §4.5 tick cap, §7 (`reference/`, `eval.csv`), §8.4 (`farm eval`), §13 (decisions); `README.md`; S6 entry in `docs/SLICES.md`.
- Existing runs keep their own `config.json`, so S4 and S5 runs still replay as they were trained after the defaults change.
- Compute: tuning runs many short training runs (about 100 generations each) in the background, a few at a time; the reference run takes about 10 to 15 minutes.
- No new dependencies.
