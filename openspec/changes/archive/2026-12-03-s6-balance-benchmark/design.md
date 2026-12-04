# Design

## Context

See proposal.md for the motivation. What shapes the approach:

**Baseline.** The S4 run (`runs/20261202-190544_s4-check`, starting defaults, 50 generations), with generations 0 and 49 each played on 10 fresh seeds (not the final evaluation seeds, which do not exist yet):

| Species | Gen 0 life | Gen 49 life | Improvement | Gen 0 deaths (starved / caught) | Gen 49 (starved / caught / alive) |
| --- | --- | --- | --- | --- | --- |
| Bird | 11.6 s | 14.5 s | ×1.25 | 32 / 8 | 20 / 20 / 0 |
| Rabbit | 19.7 s | 25.9 s | ×1.32 | 18 / 22 | 11 / 29 / 0 |
| Mouse | 27.2 s | 53.4 s | ×1.96 | 4 / 34 | 12 / 20 / 8 |

Per round of 40 critters per species. Generation-0 rounds end at about tick 1280; generation-49 rounds always reach the 2700-tick cap.

What the numbers say:

- Generation-0 lifetimes of birds and rabbits are set by the energy reserve: a critter that never eats starves after exactly its maximum reserve (the bird's median is 300 ticks, its 10 s reserve). The reserve is the baseline the criterion divides by. Generation-0 mice are different: 34 of 40 are caught by foxes before their 35 s reserve runs out.
- The mouse is capped by the round: 3 × 27.2 s = 82 s of a 90 s round.
- Evolved critters die to foxes more than to hunger (gen 49: half the birds, 72% of the rabbits, half the mice). Evasion is not paying off yet.
- The bird is the furthest from the goal. Its 4 s per apple and 10 s reserve mean it must find an apple every 4 s.

**Cost.** One tick costs about 0.37 ms on average on the development machine (18 cores, Apple Silicon), so a 2700-tick round of an evolved generation takes about 1 s, and a 5400-tick round about 2 s. Training is single-process; separate runs can play in parallel.

**User decisions for this slice.** The round's tick cap may rise up to 5400 ticks (3 min). Claude conducts the tuning and records it here, and stops to consult the user only if the criterion cannot be met with the levers the PRD gives S6.

## Goals / Non-Goals

**Goals:**

- A fair, repeatable measure of a run (`farm eval`), the same for every run, so experiments can be compared.
- A fast experiment loop that needs no code edits (`farm train --set`).
- Tuned defaults that meet criterion S1 for every species with some margin, on more than one run seed.
- A reference run in the repository that S7 to S9 build on, with tests that fail when it drifts from the code.

**Non-Goals:**

- Changing what critters sense or how fitness is computed. PRD §3 fixes both: fitness is survival time only.
- Changing the brain's 16 → 16 → 2 topology or the 40 critters per species: the slides are drawn for them.
- A hyperparameter-search tool in the repository. Experiments are shell commands, recorded in the log below.
- Multiprocessing inside `farm` (a PRD non-goal). Parallel experiments are separate processes.

## Decisions

### 1. Evaluation seeds come from their own fixed stream

The k-th evaluation seed is `SeedSequence([EVAL_SALT, k])`, the same way `round_seed` salts training seeds. It does not depend on the run seed, so every run and every generation is measured on the same rounds, and asking for more seeds extends the list without changing the first ones.

Alternatives: seeds 0 to 9 would work but could be confused with run seeds and `--seed` values; seeds derived from the run seed would make runs with different seeds incomparable.

### 2. A generation is evaluated alone, with all of its genomes

Each listed generation plays its rounds exactly as in training: its 40 genomes per species, alone on the farm, with the run's configuration. The mean lifetime is then the generation's fitness on rounds it never trained on, and "final generation" means the whole population, mutated children included, as the PRD says.

Alternatives: evaluating only the elites (`best.npz`) would overstate learning; evaluating generations together, as the best mix does, would let them interact (shared apples, foxes chase the nearest critter) and blur the ratio.

### 3. Evaluation code

`src/farm/evaluation.py` (numpy only) holds `eval_seed(k)`, `evaluate_run(run, generations, seeds)`, which uses `FarmEnvironment.evaluate` once per generation with every seed, and a summary per species and generation computed from the `RoundResult`s. The standard deviation is across seeds, of each round's species mean (population form, so it is 0 with one seed). The improvement compares the first and the last listed generation, in the order given.

`farm eval` prints the rows of each generation as soon as its rounds finish, which doubles as progress, then the improvement (illustrative numbers):

```
eval: runs/20261203-101500_reference, 10 seeds
 gen  species   life (s)       apples  caught  starved  alive  round (s)
   0  bird      11.6 ± 0.4      1.20     8.3     31.7    0.0      42.6
   0  rabbit    19.7 ± 0.6      1.38    21.5     17.6    0.9      42.6
   0  mouse     27.2 ± 1.1      1.40    34.4      3.6    2.0      42.6
 299  bird      ...
improvement, gen 0 to 299 (criterion S1: x3):
  bird    x3.41  met
  rabbit  x3.80  met
  mouse   x3.12  met
criterion S1: met for every species
```

The CSV written by `--out` keeps ticks (`mean_life_ticks`, `life_std_ticks`, `round_ticks`), like `metrics.csv`; the printed table converts to seconds.

### 4. `--set` builds a new configuration from the defaults' dictionary

`config.with_overrides(config, {"foxes.speed": "4.5", ...})` walks `config.to_dict()`, replaces each named value, and rebuilds with `FarmConfig.from_dict`, which already rejects unknown keys and invalid values with an error that names the parameter. Species are addressed by name (`critters.species.mouse.max_energy_s`). A value is read as the type of the value it replaces: an integer parameter takes `3` but not `2.5`, a float takes `3` or `4.5`, a boolean takes `true` or `false`, text stays text. Later `--set` of the same parameter wins. The CLI turns any error into a usage error (status 2) before the run directory is created.

Alternatives: `--config FILE` with a partial JSON is heavier for one-off experiments, and species would have to be given whole; it can be added later if needed.

### 5. Generations kept as levels

`Run.available_generations()` returns the generation files and the generations of the level files, merged and sorted. `Run.generation(g)` reads `generations/gen_g.npz`, or else the first level file whose generation is g. Reading a level's generation number opens the `.npz` lazily, which is cheap for five files. Replays and evaluations use the available list for `last` and for their errors, which print it compactly: `0 to 49`, or `0, 18, 25, 40, 49` when there are gaps.

### 6. How the tuning is done

- **Screening.** Each candidate is a set of `--set` overrides, trained for 100 generations with run seed 0 into `runs/tuning/`, then measured with `farm eval --gens 0,last`. Up to 6 run in parallel in the background, each with `OMP_NUM_THREADS=1` and `VECLIB_MAXIMUM_THREADS=1` so that numpy threads do not compete.
- **Confirmation.** A candidate that meets ×3 at 100 generations, or is clearly heading there, is trained for 300 generations with run seeds 0 and 1. It is accepted when both meet the criterion with a margin, aiming for ×3.3 on the weakest species, so the reference run is not a lucky seed.
- **Levers, in the order the baseline suggests:**
  1. **Tick cap**, up to 5400. It removes the mouse's ceiling. The cost is up to 2× longer rounds for evolved generations.
  2. **Reserves and energy per apple.** Shorter reserves make foraging matter from the start and lower the do-nothing baseline. The species keep their order (the bird is the fastest with the smallest reserve, the mouse the slowest with the largest), so they still differ (PRD G3).
  3. **Fox pressure**: count, speed, rest after a catch, grace period. Slower or fewer foxes make evasion learnable.
  4. **Apple supply**: initial count, spawn interval, cap.
  5. **Genetic algorithm**: mutation rate and standard deviation, parent pool.
  6. **Rounds per generation** (2 instead of 1), if the fitness curves are too noisy for selection to work.
  7. **Fox turn-rate limit**, last, and only if catches still dominate with slower foxes. It is a new mechanic: a fox heading, a `foxes.max_turn` parameter (no limit by default), and a requirement added to the `foxes` spec during apply.
- **Guard rails.** Fitness stays survival time. Generation-0 rounds must still end by the species condition, so early training stays fast. One round stays within 3 s (criterion S3), checked on evolved generations.
- **Log.** Every experiment gets a row in the tuning log below: overrides, generations, seed, improvement per species, absolute lifetimes, seconds per round, and a note.
- **Stop rule.** If the levers above are exhausted (about 25 screening runs) and a species still misses ×3, Claude stops and reports the best configuration and its numbers to the user. Levers outside the PRD's list (for example, starting a round below a full reserve, or changing the senses) need the user's approval.

### 7. Open questions decided

- **Difficulty over generations: no, fixed difficulty.** The criterion compares generation 0 and the final generation on the same farm. The skill levels are chosen from the fitness curve, which assumes a fixed environment. A changing farm would also make the S8 charts hard to read.
- **Fox turn-rate limit: not adopted.** Over seeds 0 to 3, a limit of 0.1 rad per tick gave the bird a mean of ×3.29, against ×3.35 without it, and the worst seed still missed ×3 (#25 to #28). It did no better with the PRD's fox speed (#29, #30), or with more agile critters (#35, #36). The bird's problem was its reserve, not the foxes' turning (#41, #42). The parameter `foxes.max_turn` stays in the code, with no limit by default, so the logged experiments can be run again. Its requirement is in the `foxes` delta.
- **Rounds per generation: stays at 1.** With the same number of rounds, 2 rounds per generation did worse for every species (#16 against #12). Over 300 generations, 2 rounds fixed the bird on the seeds that were bad for e12 (#37, #38), but training took twice as long. A 15 s bird reserve fixed the same seeds with 1 round (#41, #42).
- **Scarcer food late in the round: not adopted.** Late in the round the field fills up with apples. A lower cap (100 or 120 apples, #54 to #57) keeps the field from filling, but late hunger rises on one seed and falls on the other, every round still lasts the full 180 s, and #56 misses ×3 for the rabbit. Survivors live or die by escaping the foxes, not by finding food. Apples that rot were not tried: as long as one apple spawns every tick, a rotten apple is replaced on the next tick (see "What the experiments show"). The cap stays at 200.
- **New foxes during the round: adopted, by the user's decision.** As the critters learn to escape, more of them live to the tick cap, and a round would tend to go on for ever: 37.5 of 120 are alive at 180 s in #53. So, after the grace period, a new fox arrives every 20 s (`foxes.new_fox_every_s`, none turns it off). It takes the next corner opening in turn, as a fifth fox at tick 0 would, and walks in like the first foxes. A saved run whose `config.json` has no `new_fox_every_s` loads with none, so older runs, the tuning runs and #53's reference run still play as they were trained. With 4 foxes at the start, there are 12 by 180 s (arrivals at 23, 43, ..., 163 s). Played with new foxes, #53's last generation, trained without them, has 11.3 critters alive at 180 s instead of 37.5, and between 60 and 150 s it loses about 16 critters to the foxes per 30 s instead of 8. The rounds still last 177 s on average. Trained with new foxes, the mouse, the slowest species, misses ×3 (#58: ×2.56). A new fox every 30 s meets ×3 on seeds 0 and 1 but leaves 21 to 28 critters alive at 180 s, almost as many as without new foxes (#59, #60). Keeping 20 s and making the mouse faster, 6.25 instead of 5.75 (1.39× the fox, still slower than the rabbit), meets ×3 on both seeds with 8 to 11 critters alive at 180 s (#61, #62). The user chose this. The tick cap stays: by the end of training most rounds still reach it, as the critters catch up with the foxes, but with 7 to 9% of the critters alive instead of 31%.

### 8. Tuned defaults

Accepted after the tuning log below (#41 to #46, "final", then #61 and #62 with new foxes), against the S4 defaults:

| Parameter | S4 | S6 |
| --- | --- | --- |
| `round.max_ticks` | 2700 (90 s) | 5400 (180 s) |
| `apples.spawn_interval_ticks` | 4 | 1 |
| `apples.max_count` | 110 | 200 |
| `foxes.speed` | 5.0 | 4.5 |
| bird `energy_per_apple_s` | 4 | 6 |
| bird `max_energy_s` | 10 | 15 |
| `foxes.new_fox_every_s` | (none) | 20 (§7) |
| mouse `speed` | 5.75 | 6.25 (§7) |

Everything else keeps its S4 value, including the genetic algorithm and 1 round per generation.

The accepted values replace the defaults in `src/farm/config.py`. The changed requirements are copied whole into MODIFIED deltas of their capabilities (`round-lifecycle`, and whichever of `critters`, `foxes`, `apple-supply`, `genetic-algorithm` and `evolution-loop` change), and the PRD tables are updated. Tests that assert a default value are updated to the new value. Tests that only happen to use the defaults are left alone if they still pass, or given an explicit configuration if the behavior they check depends on the old values.

### 9. The reference run is kept in `reference/`

After tuning: `farm train --generations 300 --name reference --seed S`, where S is a confirmation seed that met the criterion, with the new defaults and no `--set`. Then `farm eval --run runs/<dir> --out runs/<dir>/eval.csv`. Then `config.json`, `metrics.csv`, `best.npz`, `eval.csv` and `levels/` are copied into `reference/` at the repository root, about 1 MB in all. The README documents the commands. The full run, with `generations/`, stays in `runs/` on the development machine for S8's milestone videos (generations 10 and 50).

Alternatives: a `farm keep` command would be used once per slice. Keeping it under `runs/` would need `.gitignore` exceptions. `presentation/` is S9's folder, and S7 and S8 read the reference run before the presentation exists.

### 10. Tests that guard the reference run

`tests/test_reference.py` checks:

- the files exist;
- `reference/config.json` equals `FarmConfig().to_dict()`;
- `eval.csv` shows ×3 or more for every species;
- the `best` level, replayed headless with its saved seed, reproduces its saved results (one round, about 2 s).

The first two fail whenever a later change alters the defaults or the simulation. That is intended: it is the signal to train the reference run again. Re-running the full evaluation and comparing it with `eval.csv` takes about a minute, so it is a verification step of this change rather than part of the default test suite.

## Risks / Trade-offs

- [The bird cannot reach ×3 with the PRD's levers] → Stop rule (Decision 6): report the numbers to the user and ask before using any other lever.
- [The ratio is improved by lowering the baseline (shorter reserves) rather than by learning] → The evaluation also prints absolute lifetimes and causes of death. The log records both. A configuration is accepted only if final-generation critters clearly forage and flee when watched (criterion S2).
- [A 5400-tick cap doubles the cost of evolved rounds] → Raise the cap only as far as the mouse needs. Check the seconds per round in every experiment against the 3 s of criterion S3.
- [A lucky run seed passes the criterion] → Confirm on two run seeds, aiming for a ×3.3 margin.
- [Choosing configurations by their evaluation results overfits the 10 evaluation seeds] → Training never sees them, and the second run seed's confirmation is evidence the gains are real.
- [Changing the defaults breaks tests and invalidates the S4 and S5 runs' meaning] → Runs carry their own `config.json`, so they still replay as trained. The tests that assert defaults are updated in the same change.
- [Parallel experiments slow each other down] → At most 6 at a time, numpy single-threaded.

## Migration Plan

Nothing to migrate. Old runs keep their configuration. After this change, `reference/` is the run that later slices use. If a later change alters the defaults or the simulation, the reference tests fail, and the reference run is trained again with the commands in the README.

## Tuning log

On an idle machine, one round of the 300th generation of #13 takes 2.72 s (5400 ticks); generation 0 takes 0.70 s (1365 ticks).

Each row is one experiment: `farm train --set ...` for the generations shown, then `farm eval --gens 0,last --seeds 10`. Improvement is the last generation's mean lifetime over generation 0's; lifetimes are in seconds. s/round is the training's mean time per round.

Override sets used below:

| Name | `--set` values |
| --- | --- |
| cap | `round.max_ticks=5400` |
| reserves | `critters.species.bird.max_energy_s=6`, `...rabbit.max_energy_s=12`, `...mouse.max_energy_s=20` |
| foxes3 | `foxes.count=3`, `foxes.speed=4.5` |
| foxes4.5 | `foxes.speed=4.5` (4 foxes) |
| apples2 | `apples.spawn_interval_ticks=2`, `apples.max_count=150` |
| apples1 | `apples.spawn_interval_ticks=1`, `apples.max_count=200` |
| bird6 | `critters.species.bird.energy_per_apple_s=6` |
| e12 | cap, apples1, foxes4.5, bird6 (experiment 12) |
| turn0.1 | `foxes.max_turn=0.1`: the fox turn-rate limit (lever 7), added after #24 |
| agile | `critters.max_turn=0.3` (from 0.2): a bird's turning circle shrinks from 40 to 27 units, near its 24-unit reach for an apple |
| final | e12, `critters.species.bird.max_energy_s=15`: the candidate after #42 |

| # | Overrides (from the S4 defaults) | Gens | Seed | Bird | Rabbit | Mouse | s/round | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | none (the S4 run) | 50 | 0 | ×1.31 (11.9 → 15.6) | ×1.21 (20.5 → 24.7) | ×2.00 (26.5 → 52.8) | 0.86 | Baseline. Gen 49: 46% of birds, 71% of rabbits and 51% of mice caught; rounds 89 s on average |
| 1 | cap | 100 | 0 | ×1.30 (11.9 → 15.5) | ×1.25 (20.5 → 25.5) | ×2.23 (26.5 → 59.1) | 1.18 | The cap alone frees the mouse a little; nothing else moves |
| 2 | cap, reserves | 100 | 0 | ×1.23 (7.2 → 8.8) | ×1.23 (13.0 → 16.0) | ×1.53 (19.5 → 29.9) | 0.61 | Worse: a smaller reserve lowers the baseline but leaves no time to learn |
| 3 | cap, foxes3 | 100 | 0 | ×1.23 (12.1 → 14.9) | ×2.07 (21.7 → 44.9) | ×2.46 (31.5 → 77.5) | 1.54 | Weaker foxes help the rabbit and the mouse; gen-0 mice live longer too |
| 4 | cap, apples2 | 100 | 0 | ×1.64 (13.0 → 21.3) | ×3.33 (21.4 → 71.2) | ×2.41 (27.6 → 66.6) | 1.72 | Food is the strongest lever. Birds still starve: 24 of 40 per round |
| 5 | cap, reserves, foxes3 | 100 | 0 | ×1.25 (7.4 → 9.3) | ×1.32 (13.8 → 18.2) | ×1.59 (21.5 → 34.2) | 0.69 | Smaller reserves cancel the weaker foxes |
| 6 | cap, reserves, foxes3, apples2 | 100 | 0 | ×1.38 (8.0 → 11.1) | ×2.14 (15.7 → 33.6) | ×1.94 (23.5 → 45.5) | 1.31 | Smaller reserves are dropped from here on |
| 7 | cap, apples2, foxes3 | 100 | 0 | ×1.86 (13.3 → 24.8) | ×2.21 (23.0 → 50.8) | ×2.93 (33.6 → 98.4) | 1.91 | Food and weaker foxes add up for the mouse |
| 8 | cap, apples2, bird6 | 100 | 0 | ×1.68 (13.7 → 23.0) | ×1.77 (21.3 → 37.7) | ×2.41 (27.7 → 66.6) | 1.23 | More energy per apple alone does not free the bird: 27 of 40 caught |
| 9 | cap, apples2, foxes3, bird6 | 100 | 0 | ×2.05 (13.6 → 27.8) | ×1.35 (23.7 → 31.9) | ×3.18 (33.2 → 105.5) | 2.03 | The rabbit drops to ×1.35 here against ×2.21 in #7: one run seed is noisy |
| 10 | cap, apples2, foxes4.5, bird6 | 100 | 0 | ×1.82 (13.5 → 24.5) | ×2.20 (22.0 → 48.5) | ×3.45 (29.8 → 102.7) | 1.90 | Four slower foxes do as well as three: the corners keep one fox each |
| 11 | cap, apples1, bird6 | 100 | 0 | ×2.10 (15.9 → 33.4) | ×3.33 (21.8 → 72.6) | ×2.24 (28.6 → 64.2) | 1.74 | Twice the apples again: the bird and the rabbit gain, the mouse is caught (29 of 40) |
| 12 | cap, apples1, foxes4.5, bird6 | 100 | 0 | ×3.03 (15.3 → 46.3) | ×3.45 (21.9 → 75.6) | ×3.57 (29.2 → 104.4) | 2.35 | **First to meet ×3 for every species**, with four foxes. To be confirmed at 300 generations |
| 13 | e12 | 300 | 0 | ×4.36 (15.3 → 66.7) | ×3.94 (21.9 → 86.4) | ×4.27 (29.2 → 124.7) | 2.69 | Confirmation, seed 0. 13.5 min with 6 runs in parallel |
| 14 | e12 | 300 | 1 | ×3.13 (14.4 → 45.0) | ×4.50 (24.1 → 108.5) | ×3.96 (27.5 → 108.8) | 2.63 | Confirmation, seed 1: met, but the bird is below the ×3.3 margin |
| 15 | e12 | 100 | 1 | ×2.31 (14.4 → 33.1) | ×2.08 (24.1 → 50.2) | ×4.28 (27.5 → 117.7) | 2.43 | Seed 1 at 100 generations: behind seed 0, catches up by 300 |
| 16 | e12, `evolution.rounds_per_generation=2` | 50 | 0 | ×2.33 (15.3 → 35.6) | ×3.14 (21.9 → 68.8) | ×2.81 (29.2 → 82.1) | 1.94 | Same rounds as #12 (100 × 1): worse for every species. Rounds per generation stay at 1 |
| 17 | e12, `evolution.mutation_std=0.1` | 100 | 0 | ×3.22 (15.3 → 49.2) | ×3.16 (21.9 → 69.3) | ×3.91 (29.2 → 114.3) | 2.40 | About the same as #12, a slightly better bird |
| 18 | e12, `evolution.mutation_rate=0.05` | 100 | 0 | ×2.06 (15.3 → 31.5) | ×2.96 (21.9 → 65.0) | ×3.40 (29.2 → 99.4) | 2.35 | Worse: less mutation slows learning |
| 19 | e12, `evolution.mutation_std=0.1` | 300 | 0 | ×4.85 (15.3 → 74.1) | ×3.93 (21.9 → 86.1) | ×4.20 (29.2 → 122.6) | 2.84 | |
| 20 | e12, `evolution.mutation_std=0.1` | 300 | 1 | ×2.60 (14.4 → 37.4) | ×3.86 (24.1 → 93.1) | ×4.09 (27.5 → 112.6) | 2.69 | Smaller mutations do not make the bird reliable |
| 21 | e12, `critters.species.bird.energy_per_apple_s=7` | 300 | 0 | ×2.64 (15.2 → 40.2) | ×5.27 (22.4 → 117.9) | ×3.88 (29.3 → 113.5) | 2.58 | |
| 22 | e12, `critters.species.bird.energy_per_apple_s=7` | 300 | 1 | ×4.82 (14.1 → 68.2) | ×4.04 (23.7 → 95.9) | ×4.25 (27.5 → 117.0) | 2.73 | Neither does more energy per apple |
| 23 | e12 | 300 | 2 | ×3.49 (13.9 → 48.5) | ×3.66 (21.8 → 79.7) | ×4.70 (27.2 → 127.6) | 2.69 | |
| 24 | e12 | 300 | 3 | ×2.41 (15.4 → 37.0) | ×3.91 (22.7 → 88.8) | ×3.46 (28.6 → 98.9) | 2.75 | **e12 misses ×3 for the bird on seed 3.** Over seeds 0 to 3 the bird lands either near 70 s (a run that finds a strategy) or near 37 to 48 s, with 23 to 27 of 40 birds caught per round: the birds cannot learn to escape |
| 25 | e12, turn0.1 | 300 | 0 | ×3.67 (16.3 → 59.9) | ×4.00 (22.7 → 90.8) | ×3.93 (31.5 → 123.7) | 2.66 | |
| 26 | e12, turn0.1 | 300 | 1 | ×2.74 (14.4 → 39.4) | ×3.92 (24.8 → 97.2) | ×4.51 (29.0 → 130.9) | 2.77 | |
| 27 | e12, turn0.1 | 300 | 2 | ×3.05 (14.4 → 43.7) | ×4.53 (23.0 → 104.4) | ×4.26 (28.9 → 123.3) | 2.79 | |
| 28 | e12, turn0.1 | 300 | 3 | ×3.69 (15.5 → 57.1) | ×3.80 (23.8 → 90.5) | ×3.75 (30.9 → 115.9) | 2.73 | Over seeds 0 to 3 the bird averages ×3.29, as without the limit (×3.35); the worst seed improves (×2.74 against ×2.41) but still misses |
| 29 | e12, turn0.1, `foxes.speed=5.0` | 300 | 1 | ×4.16 (14.2 → 59.1) | ×2.35 (25.1 → 58.8) | ×3.50 (28.5 → 99.8) | 2.72 | |
| 30 | e12, turn0.1, `foxes.speed=5.0` | 300 | 3 | ×3.00 (15.6 → 46.7) | ×4.60 (23.2 → 106.8) | ×3.56 (31.0 → 110.3) | 2.47 | Faster foxes with a limit: no better. The limit alone does not make the bird reliable |
| 31 | e12, agile | 300 | 0 | ×2.66 (14.7 → 39.1) | ×4.79 (22.3 → 107.1) | ×3.63 (30.6 → 111.2) | 2.67 | |
| 32 | e12, agile | 300 | 1 | ×2.54 (13.8 → 35.0) | ×5.04 (24.3 → 122.6) | ×4.13 (27.4 → 113.2) | 2.72 | |
| 33 | e12, agile | 300 | 2 | ×2.97 (13.4 → 39.8) | ×4.21 (22.2 → 93.6) | ×4.45 (25.8 → 114.9) | 2.59 | |
| 34 | e12, agile | 300 | 3 | ×4.76 (15.0 → 71.4) | ×3.48 (22.4 → 78.0) | ×4.80 (29.2 → 139.9) | 2.56 | |
| 35 | e12, agile, turn0.1 | 300 | 1 | ×2.79 (14.6 → 40.6) | ×4.26 (24.7 → 105.0) | ×3.73 (29.0 → 108.1) | 2.67 | |
| 36 | e12, agile, turn0.1 | 300 | 3 | ×2.85 (15.2 → 43.4) | ×4.30 (22.9 → 98.3) | ×4.20 (29.7 → 125.0) | 2.61 | Agility helps the rabbit, not the bird (mean ×3.23 over seeds 0 to 3): the turning circle was not the bird's problem |
| 37 | e12, `evolution.rounds_per_generation=2` | 300 | 1 | ×4.57 (14.4 → 65.6) | ×5.05 (24.1 → 121.8) | ×4.52 (27.5 → 124.3) | 2.78 | 27.8 min |
| 38 | e12, `evolution.rounds_per_generation=2` | 300 | 3 | ×3.33 (15.4 → 51.2) | ×4.72 (22.7 → 107.3) | ×3.78 (28.6 → 108.2) | 2.55 | Two rounds fix the bad seeds, at twice the training time (25.5 min) |
| 39 | e12, `evolution.elites=4`, `evolution.parents=16` | 300 | 1 | ×2.88 (14.4 → 41.4) | ×3.50 (24.1 → 84.4) | ×4.62 (27.5 → 127.1) | 2.45 | |
| 40 | e12, `evolution.elites=4`, `evolution.parents=16` | 300 | 3 | ×2.67 (15.4 → 41.0) | ×4.64 (22.7 → 105.4) | ×4.27 (28.6 → 122.2) | 2.44 | A wider parent pool does not help |
| 41 | e12, `critters.species.bird.max_energy_s=15` | 300 | 1 | ×5.50 (18.1 → 99.4) | ×3.48 (24.5 → 85.2) | ×3.64 (28.2 → 102.8) | 2.58 | |
| 42 | e12, `critters.species.bird.max_energy_s=15` | 300 | 3 | ×4.90 (20.7 → 101.6) | ×4.07 (22.4 → 91.1) | ×3.41 (31.1 → 106.1) | 2.70 | **A 15 s reserve frees the bird** on both bad seeds, at no extra cost: like #2 in reverse, a bigger buffer leaves time to learn. The species keep their order (reserves 15, 20, 35 s) |
| 43 | final | 300 | 0 | ×5.04 (20.6 → 103.6) | ×4.14 (23.3 → 96.2) | ×3.84 (30.9 → 118.5) | 2.92 | |
| 44 | final | 300 | 2 | ×5.41 (19.0 → 102.8) | ×4.45 (22.9 → 102.0) | ×4.55 (27.9 → 126.6) | 2.93 | |
| 45 | final | 300 | 4 | ×4.37 (20.8 → 90.9) | ×3.44 (24.6 → 84.7) | ×4.33 (28.3 → 122.6) | 2.95 | |
| 46 | final | 300 | 5 | ×5.56 (19.6 → 109.2) | ×3.11 (24.0 → 74.7) | ×4.28 (28.8 → 123.4) | 2.85 | With #41 and #42: every species meets ×3 on all six seeds 0 to 5. But one evolved round takes 2.89 s on an idle machine (31 critters alive at the end), close to criterion S3's 3 s |
| 47 | final, `foxes.speed=5.0` | 300 | 1 | ×4.27 (18.4 → 78.6) | ×3.71 (23.8 → 88.6) | ×4.15 (26.9 → 111.6) | 2.73 | |
| 48 | final, `foxes.speed=5.0` | 300 | 3 | ×4.68 (20.0 → 93.7) | ×4.23 (21.9 → 92.8) | ×3.62 (28.6 → 103.7) | 2.93 | The PRD's fox speed also meets ×3 on the two seeds that were bad for e12; an evolved round takes 2.52 s (26 alive at the end) |
| 49 | final, `foxes.speed=5.0` | 300 | 0 | ×3.55 (20.2 → 71.9) | ×3.94 (22.1 → 86.8) | ×2.67 (29.2 → 78.1) | 2.55 | Misses ×3 for the mouse: 27.9 of 40 mice caught per round |
| 50 | final, `foxes.speed=5.0` | 300 | 2 | ×4.32 (18.6 → 80.3) | ×4.18 (22.2 → 92.7) | ×4.55 (25.7 → 117.1) | 2.68 | |
| 51 | final, `foxes.speed=5.0` | 300 | 4 | ×3.58 (19.7 → 70.7) | ×2.98 (24.1 → 71.7) | ×4.12 (27.2 → 111.8) | 2.70 | Misses ×3 for the rabbit |
| 52 | final, `foxes.speed=5.0` | 300 | 5 | ×4.94 (19.3 → 95.4) | ×4.09 (23.3 → 95.3) | ×3.83 (27.7 → 106.0) | 2.72 | **Foxes at 5.0 pass on 4 of the 6 seeds (#47 to #52), foxes at 4.5 on all 6 (#41 to #46): "final", with foxes at 4.5, is accepted.** Its weakest result is ×3.11 (rabbit, seed 5); seed 0, the default run seed, gives ×3.84 or more for every species |
| 53 | none (the S6 defaults): the reference run | 300 | 0 | ×5.04 (20.6 → 103.6) | ×4.14 (23.3 → 96.2) | ×3.84 (30.9 → 118.5) | 2.64 | `farm train --generations 300 --name reference`, alone on an idle machine: 13.2 min in all. Its `eval.csv` is byte-identical to #43's. One round of generation 299 takes 2.85 s (5400 ticks, 31 critters alive at the end): criterion S3 is met |
| 54 | final, `apples.max_count=100` | 300 | 0 | ×3.97 (18.0 → 71.4) | ×4.07 (20.9 → 85.0) | ×3.49 (28.6 → 100.1) | 2.27 | A lower apple cap, so that food stays scarce late in the round (see below). Four runs in parallel (#54 to #57), so s/round is not comparable with #41 to #46 |
| 55 | final, `apples.max_count=100` | 300 | 1 | ×4.75 (16.6 → 79.0) | ×4.63 (22.4 → 103.7) | ×4.17 (26.2 → 109.4) | 2.39 | |
| 56 | final, `apples.max_count=120` | 300 | 0 | ×3.31 (19.3 → 63.7) | ×2.84 (21.1 → 59.8) | ×3.75 (29.1 → 109.3) | 2.27 | Misses ×3 for the rabbit: 26.0 of 40 caught per round |
| 57 | final, `apples.max_count=120` | 300 | 1 | ×6.17 (17.2 → 105.8) | ×3.15 (23.4 → 73.9) | ×4.85 (27.5 → 133.4) | 2.40 | |
| 58 | none (the S6 defaults with a new fox every 20 s): the reference run trained again | 300 | 0 | ×4.06 (20.1 → 81.8) | ×3.36 (22.5 → 75.6) | ×2.56 (29.9 → 76.7) | 2.22 | Alone on an idle machine: 11.1 min. **Misses ×3 for the mouse**, the slowest species: per round 22.6 of 40 mice are caught and 15.7 starve, and a mouse eats 12 apples instead of 22.5 in #53. 9.3 of 120 critters are alive at 180 s, against 37.5. In training, 0 to 4 of every 30 rounds reach the tick cap until generation 240, then 12 to 14: the critters catch up with the foxes. Not copied into `reference/` |
| 59 | new foxes, `foxes.new_fox_every_s=30` | 300 | 0 | ×3.77 (20.4 → 77.1) | ×4.13 (23.1 → 95.4) | ×3.97 (30.4 → 120.5) | 2.60 | A gentler ramp: 9 foxes by 180 s. Four runs in parallel (#59 to #62). 27.8 of 120 alive at 180 s; in training, 57 of the last 60 rounds reach the tick cap |
| 60 | new foxes, `foxes.new_fox_every_s=30` | 300 | 1 | ×4.18 (17.9 → 74.9) | ×3.83 (24.2 → 92.5) | ×4.19 (27.9 → 117.1) | 2.61 | 20.8 alive at 180 s; 56 of the last 60 rounds reach the cap. Meets ×3 on both seeds, but the rounds go back to the cap |
| 61 | new foxes, `critters.species.mouse.speed=6.25` | 300 | 0 | ×3.79 (19.9 → 75.5) | ×3.53 (22.0 → 77.7) | ×3.45 (30.5 → 105.1) | 2.73 | A new fox every 20 s, and a faster mouse: 1.39× the fox, still slower than the rabbit. 11.2 alive at 180 s; 56 of the last 60 rounds reach the cap |
| 62 | new foxes, `critters.species.mouse.speed=6.25` | 300 | 1 | ×3.97 (18.6 → 73.7) | ×3.51 (24.4 → 85.4) | ×3.52 (27.4 → 96.3) | 2.50 | 8.0 alive at 180 s; 44 of the last 60 rounds reach the cap. Meets ×3 on both seeds, the weakest at ×3.45 |
| 63 | none (the S6 defaults: a new fox every 20 s, mouse speed 6.25): the reference run | 300 | 0 | ×3.79 (19.9 → 75.5) | ×3.53 (22.0 → 77.7) | ×3.45 (30.5 → 105.1) | 2.55 | `farm train --generations 300 --name reference`, alone on an idle machine: 12.7 min in all. Its `eval.csv` is byte-identical to #61's. Levels: generations 0, 15, 50, 124 and 299. One round of generation 299 takes 2.61 to 2.80 s (5400 ticks, 4 to 8 critters alive at the end): criterion S3 is met. Copied into `reference/` |

### What the experiments show

The bird's training curve (mean fitness, smoothed over 9 generations) explains the spread: it does not climb steadily but swings by about ±10 s over tens of generations. Run #26 reached 50 s at generation 150 and ended at 38 s. Whether the last generation sits on a peak or in a trough decides the bird's improvement. That points to noisy selection (one round per generation, the deaths to foxes largely luck) rather than a limit of the bird's body.

The 15 s bird reserve works like #2 in reverse: a bigger buffer gives a bird that has not yet learned to escape the time to find its next apple, so selection sees more than luck. With it, the bird lands near 100 s on every seed (#41 to #46), against 37 to 67 s with a 10 s reserve (#13, #14, #23, #24).

Foxes at the PRD's speed of 5.0 leave less margin: 4 of 6 seeds pass (#47 to #52), against 6 of 6 at 4.5 (#41 to #46). One evolved round takes 2.52 s at 5.0 and 2.89 s at 4.5 on an idle machine, both within criterion S3. Speed 4.5 is chosen, as the criterion is about learning on any seed.

Snapshots of #43 (the configuration accepted before new foxes, run seed 0), last generation, with its saved round seed:

- **Tick 300:** all 120 critters alive, none caught (generation 0 has lost 10 to foxes by then). The field is full, 200 of 200 apples, because every critter is full and full critters do not eat. The mice wait bunched in the courtyard while the foxes walk in; the birds line up along the top and bottom fences.
- **Tick 900:** 74 apples left, so the critters have eaten about 126 since tick 300; 108 alive, 6 starved, 6 caught.
- **Tick 1800:** the four foxes are in the middle and the critters along the fences and in the corners, away from them; 91 alive. Apples pile up in the middle, near the foxes: the critters trade food for safety.

Fleeing shows in the stills; foraging shows in the apple counts. Criterion S2 is judged by watching (task 7.1).

Food late in the round (#54 to #57). In #53's last generation, over the 10 evaluation seeds, the field holds 171 apples at 90 s and 199 at 180 s, and only 1 to 2 critters starve per 30 s after 90 s. A critter eats every apple it touches unless its energy is full, which after one tick of drain it never is, so how much it eats follows the apples on the field rather than its need: about 0.54 apples/s each at 150 to 180 s, against a need of 0.07 (mouse) to 0.17 (bird). Apples that rot would not change this: with one apple spawned per tick, a rotten apple is replaced at the next tick, so rotting cuts the stock only if apples last under about 7 s, and then all through the round. A lower cap was tried instead:

| Last generation, 10 evaluation seeds | #53, seed 0, cap 200 | #54, seed 0, cap 100 | #41, seed 1, cap 200 | #55, seed 1, cap 100 |
| --- | --- | --- | --- | --- |
| Apples on the field at 90 / 180 s | 171 / 199 | 100 / 100 | 178 / 197 | 99 / 100 |
| Apples eaten per living critter per s, 150 to 180 s | 0.54 | 0.35 | 0.52 | 0.35 |
| Starved per 30 s after 90 s, as a share of those alive at the window's start | 3% | 4 to 8% | 5 to 9% | 3 to 5% |
| Caught at 150 to 180 s | 5.9 | 7.0 | 6.7 | 5.9 |
| Alive at 180 s (of 120) | 37.5 | 19.0 | 27.8 | 28.9 |
| One round on an idle machine (3 seeds) | 2.87 to 2.99 s | 2.40 to 2.56 s | 2.74 to 2.81 s | 2.17 to 2.43 s |

The field stops filling up and each critter eats a third less, but it still eats 2 to 5 times its need: halving the apples does not halve the intake, as the evolved critters find the remaining apples more often. Late starvation rises on seed 0 and falls on seed 1, so the cap does not make hunger matter late in the round. Every round still lasts the full 180 s, and late deaths are still mostly catches. The gain is speed: one evolved round takes about 15% less time. The cost is margin on criterion S1: 3 of these 4 runs pass, and #56 fails with more food than #54 and #55, which points to noise rather than to the cap. Not adopted (§7).
