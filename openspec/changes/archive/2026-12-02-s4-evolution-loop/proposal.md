# Proposal

## Why

After slice S3, a round ends on its own and reports how long each critter lived, but every brain is still random. Slice S4 adds the evolution loop (PRD §3, Terms): rounds score the critters, one genetic algorithm per species breeds the next generation from the best, and each generation is saved. This is the heart of the POC: it turns "random critters" into "critters that learned", and S5 to S8 all read the runs it writes.

## What Changes

- A genetic algorithm in plain numpy (`farm.neuro`), with the PRD §6.2 defaults: rank by fitness with random tie-breaks, copy the top 2 unchanged (elitism), pick parents uniformly from the top 8, uniform crossover, Gaussian mutation (p = 0.1, σ = 0.2), refill to 40. It knows nothing about the farm.
- The farm as an environment: given the genomes of every species and a list of round seeds, it plays one round per seed and returns each critter's fitness (ticks alive, averaged over the rounds) and the round statistics.
- The evolution loop: generation 0 is drawn from the run seed; every generation plays its rounds with seeds derived from the run seed, the generation and the round number, then each species breeds its next generation. The same run seed gives the same run.
- `farm train --generations N [--name NAME] [--seed S]`: runs the loop headless and prints one line of stats per species per generation, then the time per round.
- A run directory `runs/<timestamp>_<name>/` with `config.json`, `metrics.csv`, `generations/gen_XXXX.npz` and `best.npz` (PRD §7). Files are written after every generation, so an interrupted run keeps every finished generation.
- New evolution settings in the configuration (elites, parent pool, mutation rate and size, rounds per generation), and a configuration that can be saved to `config.json` and loaded back.

## Capabilities

### New Capabilities

- `genetic-algorithm`: the generation step for one species: ranking, elitism, parent pool, pairing, crossover, mutation and refill, and its independence from the farm.
- `evolution-loop`: the environment interface, fitness, round seeds, generation 0, the loop over generations, the `farm train` command and its output, and the reproducibility of a run.
- `training-runs`: the run directory and its files (`config.json`, `metrics.csv`, generation files, `best.npz`): what each holds, when it is written, and how later slices read it back.

### Modified Capabilities

- `simulation-core`: the single configuration object now also holds the evolution parameters (PRD §6), and can be saved to JSON and loaded back unchanged.
- `farm-viewer`: the `farm` command gains the `train` subcommand.

## Impact

- New code: `src/farm/neuro/genetic.py` (numpy only, like `neuro/brain.py`), `src/farm/evolution.py` (environment, loop, run directory), plus their tests.
- Changed code: `config.py` (`EvolutionConfig`, JSON round trip), `cli.py` (`train`), `README.md`.
- `runs/` is already git-ignored. Each generation file is about 150 KB, so 300 generations take about 45 MB.
- Speed: a generation-0 round takes about 0.5 s (measured in S3); rounds get longer as critters survive longer, up to about 1.1 s at the 2700-tick cap, so 300 generations of one round take at most about 6 minutes. No multiprocessing (PRD non-goal).
- No new dependencies.
