# Design

## Context

See proposal.md for why this slice comes next and specs/ for the required behavior. The terms (environment, genetic algorithm, evolution loop, run) are defined in PRD §3, Terms. Facts from the S1–S3 code that shape the approach:

- `play_round(config, seed, genomes)` (`sim/round.py`) plays one headless round and returns a `RoundResult` of arrays in genome order: `species`, `ticks_alive`, `apples_eaten`, `outcome`, plus `end_tick`, `end_reason` and `of_species(name)` slices. A generation-0 round takes about 0.5 s; one at the 2700-tick cap about 1.1 s.
- `random_population(config, seed)` (`sim/critters.py`) draws generation-0 genomes per species from `default_rng([seed, RANDOM_BRAINS_SALT])`, `float32`, N(0, `brain.init_std`). `farm watch --random --seed S` uses it.
- `farm.neuro` imports numpy only, checked by a subprocess test. `World(config, seed, genomes)` takes a dict of `(per_species, genome_size)` arrays per species.
- `config.py` is frozen dataclasses with `__post_init__` checks raising `ConfigError("<parameter>: ...")`. `CritterConfig.species` is a tuple of `SpeciesConfig`.
- `cli.py` builds subcommands with argparse and imports `farm.app` (which loads pygame) only for `watch` and `snapshot`.
- `runs/` is git-ignored.

## Goals / Non-Goals

**Goals:**
- Keep the genetic algorithm a small numpy module whose functions read like PRD §6.2, one function per step, because S9 puts it on a slide.
- Make a run fully reproducible from its configuration and run seed, file for file.
- Write runs in a format S5 (replay), S6 (evaluation) and S8 (charts) can read without the training code: plain `.npz` arrays, CSV and JSON.

**Non-Goals:**
- Tuning parameters or making learning convincing on 10 seeds (S6). S4 checks only that mean fitness trends upward over 50 generations with the defaults.
- Replaying a run in the window, and deciding how `watch --best` fills a round from 2 elites per species (S5).
- Resuming an interrupted run, multiprocessing, or evaluating rounds in parallel (PRD non-goal).
- Charts (S8).

## Decisions

### 1. Module layout

```
src/farm/
  neuro/genetic.py   # the genetic algorithm: numpy only, knows nothing about the farm
  evolution.py       # the environment, round seeds, the evolution loop, stats lines
  runs.py            # the run directory: create, write after each generation, load
  config.py          # + EvolutionConfig, to_dict / from_dict
  cli.py             # + farm train
```

`evolution.py` imports `farm.sim` and `farm.neuro.genetic`; `neuro/genetic.py` imports numpy only; `runs.py` imports `config` and numpy only, so S5 and S8 can load a run without the simulation. Neither `evolution.py` nor `runs.py` imports pygame, and `farm train` never imports `farm.app`.

Alternative: put the loop in `farm/sim/`. The loop is not part of the simulation (it is the thing that uses the simulation as an environment), and `sim/` must stay the farm only.

### 2. The genetic algorithm

```python
@dataclass(frozen=True)
class GeneticParams:
    elites: int = 2
    parents: int = 8
    mutation_rate: float = 0.1
    mutation_std: float = 0.2


def rank(fitness, rng) -> np.ndarray: ...  # indices, best first, random tie-breaks
def pick_parents(pool, count, rng) -> np.ndarray: ...  # (count, 2) distinct indices into the pool
def crossover(first, second, rng) -> np.ndarray: ...  # uniform, per gene
def mutate(genes, rng, rate, std) -> np.ndarray: ...  # Gaussian noise on a random subset
def next_generation(genomes, fitness, rng, params) -> np.ndarray: ...
```

- `rank`: `np.lexsort((rng.random(n), -fitness))`. The random key only matters among equal fitness, which PRD §6.1 asks for: critters alive at the end all share the end tick.
- `pick_parents`: two distinct indices uniformly, without a rejection loop: `a = rng.integers(K, size=n)`, `b = rng.integers(K - 1, size=n)`, `b += b >= a`. Every ordered pair of distinct parents is equally likely.
- `crossover`: `np.where(rng.random(shape) < 0.5, first, second)`.
- `mutate`: `genes + np.where(rng.random(shape) < rate, rng.normal(0, std, shape), 0)`, cast back to `float32`. Unbounded: the brain's `tanh` already bounds its outputs, and PRD §6.2 sets no clip.
- `next_generation`: rank → elites = the top E unchanged → `n - E` children from pairs drawn in the top K → crossover → mutate → `concatenate([elites, children])`.
- The random draws happen in a fixed order (tie keys, parents, crossover mask, mutation mask, noise), so a seed fixes the result. `GeneticParams` validates itself and raises `ValueError`, because the module cannot use the farm's `ConfigError`; `next_generation` also checks `elites <= n` and `parents <= n` against the population it gets.

Each step is a separate function so the tests check each spec rule on its own: crossover without mutation for "genes from two parents only", `mutate` on a known array for the mutation rate and size.

### 3. Configuration

`EvolutionConfig(elites=2, parents=8, mutation_rate=0.1, mutation_std=0.2, rounds_per_generation=1)` joins `FarmConfig` as `evolution`, with checks naming `evolution.<parameter>`. `EvolutionConfig.genetic_params()` builds the `GeneticParams`.

That `elites` and `parents` do not exceed `critters.per_species` is checked by `FarmConfig.check_trainable()`, which training calls before it creates the run directory, not when the configuration is created: a world with 1 to 7 critters per species is a valid farm to simulate (the S2 and S3 tests use them), it just cannot breed with a parent pool of 8.

JSON round trip:
- `to_dict()` is `dataclasses.asdict`.
- `FarmConfig.from_dict(data)` builds each section with its constructor, so every check runs again and a bad value fails with the parameter's name. The species tuple is rebuilt from the list of species dicts.
- An unknown key fails with a `ConfigError` that names it, so a typo in a hand-edited file is not silently ignored. A missing key takes its default, so S5 can still open runs from before a parameter was added in S6.

### 4. Seeds

- **Generation 0**: `random_population(config, run_seed)`, so `farm watch --random --seed S` shows exactly a run's generation 0.
- **Round seeds**: `round_seed(run_seed, generation, round)` is the first 32-bit word of `SeedSequence([run_seed, ROUND_SALT, generation, round])`. It is a plain integer, which `World` takes as its seed and which is stored in the generation file.
- **Breeding**: species `s` of generation `g` breeds with `default_rng([run_seed, BREEDING_SALT, g, s])`.

Each stream is derived from its own key instead of one generator threaded through the run, so the seeds of generation 37 do not depend on how many random numbers earlier generations used. That makes the seeds easy to check in tests and keeps a future resume or a change in rounds per generation from shifting other streams. The salts are distinct constants, like `RANDOM_BRAINS_SALT`.

### 5. The environment

```python
class FarmEnvironment:
    def __init__(self, config: FarmConfig): ...
    def evaluate(self, genomes: Mapping[str, np.ndarray], seeds: Sequence[int]) -> Evaluation: ...


@dataclass(frozen=True)
class Evaluation:
    fitness: np.ndarray  # (n,) mean ticks alive over the rounds, genome order
    rounds: tuple[RoundResult, ...]
```

`evaluate` calls `play_round` once per seed and averages `ticks_alive`. The loop talks to the farm only through `evaluate` and the species names, which keeps the PRD §10 boundary visible in code: another game would provide another class with the same `evaluate`.

### 6. The loop

```
genomes = random_population(config, run_seed)
for g in range(generations):
    seeds = [round_seed(run_seed, g, r) for r in range(rounds_per_generation)]
    evaluation = env.evaluate(genomes, seeds)
    next_genomes = {species: next_generation(genomes[species], fitness[species], rng(g, s), params)}
    run.save_generation(g, genomes, evaluation, seeds)
    run.save_best(g, {species: next_genomes[species][:elites]}, ...)
    run.append_metrics(g, metrics); print stats lines
    genomes = next_genomes
```

The next generation is bred even after the last generation, because its first E genomes are exactly that generation's elites in ranking order, with the same random tie-breaks: `best.npz` is a by-product, not a second ranking. Breeding costs microseconds.

Metrics per species and generation: best, mean and median of the species' fitness; mean apples eaten per critter per round; `caught` and `starved` counts and `round_ticks` (the end tick), each averaged over the rounds.

### 7. Output

One stats line per species per generation, columns aligned, for example:

```
gen    0  bird    best  611.0  mean  227.8  median  212.0  apples 0.40  caught  4  starved 36  ticks 1245
```

Deaths and round length are printed with `:g`, so they read as integers with one round per generation. Before the first generation the command prints the run directory; at the end, `N generations, M rounds in T s: t s per round`. Timing covers `evaluate` only, the number S3's 3 s budget is about, and it is never written to the run files, which must be identical for the same seed.

### 8. The run directory

```
runs/20261202-143005_demo/
  config.json          {"name", "seed", "generations", "config": FarmConfig.to_dict()}
  metrics.csv
  generations/gen_0000.npz
  best.npz
```

- Generation file keys: `generation`, `species_names`, `round_seeds (R,)`, `genomes_<species> (40, 306) float32`, `fitness_<species> (40,)`, `ticks_alive (R, 120)`, `apples_eaten (R, 120)`, `outcome (R, 120)`. Names are stored as a unicode array, so loading never needs `allow_pickle`.
- `best.npz` keys: `generation`, `species_names`, `genomes_<species> (E, 306)`, `fitness_<species> (E,)`.
- Writes after each generation, in this order: the generation file, `best.npz`, then the metrics rows. `.npz` files are written to a temporary name and renamed into place, so an interruption never leaves a half-written file; the metrics rows go out in one write and are flushed.
- The directory is created with `mkdir(exist_ok=False)`; an existing one is an error. `--name` must match `[A-Za-z0-9._-]+`, so it cannot escape `runs/`.
- `load_run(path) -> Run` with `config`, `seed`, `name`, `generations_saved`, `generation(n) -> SavedGeneration` and `best() -> SavedBest`. The tests use it, and so will S5.

Alternative: one HDF5 or pickle file per run. `.npz` + CSV + JSON need no new dependency and open in any tool; separate generation files make a crash lose at most one generation.

### 9. Interruption

`farm train` catches `KeyboardInterrupt` around the loop, prints `stopped: K generations finished, saved in <dir>`, and exits with status 130, the shell convention for Ctrl+C. Because each generation is complete on disk before the next starts, the finished ones are a valid run that S5 can open.

### 10. Testing approach

- Genetic algorithm: function tests with fixed seeds for every scenario in `specs/genetic-algorithm`, including the statistical ones (fixed seeds make them deterministic; the bounds hold with a margin of several standard deviations).
- Loop and run files: short runs (2–3 generations) of a small, fast configuration (4 critters per species, a parent pool of 4, a tick cap of 100) in a temporary `--runs-dir`, checking files, metrics and reproducibility. One test trains 2 default generations end to end through the CLI.
- The 50-generation check and the time per round are integration tasks, recorded in this design, not unit tests.

## Risks / Trade-offs

- [Fitness does not trend upward in 50 generations with the S3 defaults: generation-0 rounds end around tick 1200 when foxes and starvation leave 2 critters per species, which may give a noisy signal] → The integration task runs 50 generations and records the mean fitness of the first and last 10 generations per species. If a species does not improve, implementation pauses to discuss before S6 tuning.

  Measured (task 6.2), `farm train --generations 50 --name s4-check`, run seed 0:

  | Species | Mean fitness, gens 0–9 | Mean fitness, gens 40–49 | Ratio | Trend | Apples eaten | Caught per round | Starved per round |
  | --- | --- | --- | --- | --- | --- | --- | --- |
  | Bird | 349.2 | 431.0 | 1.23 | +2.0 ticks/gen | 1.00 → 3.51 | 7.0 → 18.2 | 32.9 → 21.8 |
  | Rabbit | 662.2 | 781.2 | 1.18 | +2.9 ticks/gen | 2.06 → 3.40 | 20.1 → 25.1 | 18.9 → 14.7 |
  | Mouse | 881.0 | 1558.1 | 1.77 | +16.5 ticks/gen | 1.73 → 6.57 | 30.3 → 20.7 | 7.8 → 12.4 |

  Every species improves, and every species eats more apples: they are learning to forage. Mean round length rose from 1425 to 2679 ticks, so by generation 40 most rounds reach the cap. Birds and rabbits gain slowly and more of them are caught as they live longer; mice gain the most. These are the inputs S6 starts from: its target is 3× generation 0 on 10 seeds.
- [One round per generation rewards luck] → Elites are re-tested every generation and the parent pool is 8 wide (PRD §12); rounds per generation is configurable for S6.
- [Rounds get longer as critters improve, up to about 1.1 s at the cap] → Still within 3 s; the time per round is printed by every run, so a regression shows up at once. Measured (task 6.1): 10 default generations took 0.57 s per round; the 50-generation run of task 6.2 took 0.86 s per round (43 s in all), because its later rounds run almost to the cap. Both are well within 3 s.
- [A configuration parameter added later breaks loading old runs] → Missing keys take their defaults; unknown keys fail loudly.
- [Disk use: 150 KB per generation] → 45 MB for 300 generations, under `runs/`, which is git-ignored. S6 keeps only the reference run's `best.npz` and `metrics.csv`.

## Migration Plan

Additive: no existing behavior, file or test changes, apart from the `farm --help` test that now also lists `train`. Rollback is reverting the slice's commit.
