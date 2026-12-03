# Tasks

## 1. The genetic algorithm

- [x] 1.1 Create `src/farm/neuro/genetic.py` with `GeneticParams` and its checks, `rank`, `pick_parents`, `crossover`, `mutate` and `next_generation` (design §2); verify with tests for every scenario in `specs/genetic-algorithm`: default parameters, a parent pool of 1 rejected, ranking by fitness, ties broken at random (different seeds differ, same seed repeats), elites copied unchanged at mutation probability 1, only the pool reproduces, two distinct parents with each pool member in 23–27% of 10000 pairings, genes from two parents only, half from each parent (48–52%), mutation rate 9–11%, mutation size (mean within 0.01 of 0, standard deviation within 0.01 of 0.2), forty in and forty out as `float32`, and same seed same children
- [x] 1.2 Extend the subprocess test of `farm.neuro` so a fresh interpreter imports `farm.neuro.genetic` and breeds a generation of random genomes without loading `farm.sim`, `farm.config`, `farm.render` or pygame; verify it passes

## 2. Configuration

- [x] 2.1 Add `EvolutionConfig` with the PRD §6 defaults and checks, its `genetic_params()`, and `FarmConfig.check_trainable()`, which checks that elites and the parent pool fit the population (design §3); verify with tests for "Default parameters", "Rejecting a parent pool of one", rounds per generation of 0 rejected, and a parent pool of 8 rejected for training with 4 critters per species
- [x] 2.2 Add `FarmConfig.to_dict()` and `FarmConfig.from_dict()` (design §3); verify with tests for "Saving and loading" (3 foxes, apple cap 90, 2 rounds per generation, through `json.dumps` and `json.loads`), "Loading an invalid value" (fox speed 0 names `foxes.speed`), an unknown key named in the error, a missing key taking its default, and that the default configuration round-trips to an equal object

## 3. The environment and the loop

- [x] 3.1 Create `src/farm/evolution.py` with `round_seed`, `FarmEnvironment.evaluate` and `Evaluation` (design §4, §5); verify with tests for "Scoring one generation", "One round per generation", "Two rounds per generation" (fitness is the mean of the two rounds' ticks alive) and "Seeds of a run"
- [x] 3.2 Implement breeding per species with the breeding seeds and the per-species metrics (design §4, §6); verify with tests for "Same brains as the random mode" (generation 0 of run seed 7 equals `random_population(config, 7)`), "No interbreeding" (positive bird genes, negative others, mutation off), "Elites play again", and metrics computed from a hand-made evaluation (best, mean and median fitness, mean apples, caught, starved and round ticks averaged over 2 rounds)

## 4. The run directory

- [x] 4.1 Create `src/farm/runs.py` with run creation (timestamped name, name check, error when the directory exists), `config.json`, the metrics header and rows, generation files and `best.npz` written as in design §8, and `load_run` with `SavedGeneration` and `SavedBest`; verify with tests for "Reading the configuration back", "Run directory already exists" (existing files unchanged), a name with a `/` rejected, the `.npz` keys and shapes, and "Loading a saved generation"
- [x] 4.2 Write the loop: `train(config, generations, run_seed, run_dir)` drives the environment, the genetic algorithm and the run files after every generation, and reports stats lines through a callback (design §6, §7); verify with tests on the small configuration of design §10 for "A new run" (files present), "Rows of a run" (6 rows matching the generation files), "A generation file is enough to replay it", "Best of the last generation", "Same seed, same run", and "Different seeds, different runs"
- [x] 4.3 Handle an interrupted run (design §9); verify with a test that raises `KeyboardInterrupt` from the environment during generation 5 of a small run and checks that generations 0 to 4, their metrics rows and generation 4's `best.npz` are saved, and that the stop message names 5 finished generations

## 5. Command line

- [x] 5.1 Add `farm train --generations N [--name NAME] [--seed S] [--runs-dir DIR]` to `cli.py`, printing the run directory, the stats lines and the time per round, and exiting with status 130 after an interruption (design §7, §9); verify with subprocess tests that `farm train --generations 2 --name demo --runs-dir <tmp>` exits 0 with 6 stats lines, the time per round and a complete run directory, that the training process never loads pygame, that `--generations 0` is a usage error naming `--generations`, and that `farm --help` lists `watch`, `snapshot` and `train`
- [x] 5.2 Update `README.md`: current state S4, `uv run farm train --generations 50 --name first`, what the stats columns mean, the run directory layout, and `neuro/genetic.py`, `evolution.py` and `runs.py` in the code layout; verify each documented command runs as written

## 6. Integration checks

- [x] 6.1 Train 10 default generations and record the printed time per round in `design.md` under Risks; verify the number is recorded and is 3 s or less, or that implementation pauses to profile if it is not
- [x] 6.2 Train 50 default generations with `uv run farm train --generations 50 --name s4-check` and record in `design.md` the mean fitness of generations 0–9 and 40–49 for each species; verify that each species' mean fitness trends upward, or pause and discuss with the user before going on
- [x] 6.3 Run `uv run pytest`, `uv run ruff check` and `uv run ruff format --check`; verify all pass

## Workflow follow-up

- Commit only when the user asks.
- Archive the change with `/openspec-archive-change` after the user has reviewed the result.
