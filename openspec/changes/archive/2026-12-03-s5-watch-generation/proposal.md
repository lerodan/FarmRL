# Proposal

## Why

After slice S4, `farm train` saves every generation of a run, but nothing can show them: the only way to see critters is `farm watch --random`, which plays random generation-0 brains. Slice S5 closes the minimum loop of the POC (simulate, evolve, watch). It makes any saved generation watchable, and the difference between a random brain and an evolved one visible. That difference is the whole point of the presentation.

A run of 300 generations has too many generations to browse, and its `generations/` folder is about 45 MB, so it is not kept. The presentation needs a small, fixed set of brains, from clueless to evolved, and a way to see which critters the genetic algorithm selected.

## What Changes

- **Watch a saved generation.** `farm watch --run <dir> --gen <n>` replays one round of generation `n` (or `--gen last`) with the run's own configuration. By default it uses the generation's saved round seed, so the replay shows exactly the round the generation was scored on: the same deaths at the same ticks. `--seed` plays another round with the same brains.
- **Five skill levels per run.** `dumb`, `medium`, `ok`, `good` and `best` are five generations of the run. `dumb` is generation 0, `best` is the last generation, and `medium`, `ok` and `good` are the first generations whose mean fitness, smoothed and averaged over the species, reaches 25%, 50% and 75% of the run's total gain. Each level is saved in full in `levels/` inside the run directory (about 150 KB each), so the five can be kept and watched without the `generations/` folder. `farm train` writes them when it ends; `farm levels --run <dir>` rebuilds them, and `--gens` picks the five generations by hand.
- **Watch a level.** `farm watch --run <dir> --level <name>` replays a level like a generation, with its saved round seed by default.
- **The elites wear a star.** In a replayed generation or level, the elites of each species (the top 2 by that generation's ranking, the genomes the genetic algorithm copies unchanged into the next generation) have a small star over their heads.
- **The best mix.** `farm watch --run <dir> --best` plays one round in which every species fields 8 critters from each of the five levels: the `best` level's 2 elites, wearing their stars, and 6 of their siblings, plus 8 each from `good`, `ok`, `medium` and `dumb`. It shows how the elites do against critters of every level. **BREAKING** for the plan only: S4 had left `--best` to mean "play the genomes of `best.npz`". `best.npz` is still written and holds the same elites that wear the stars.
- **Highlighted critter with sensor lines.** One critter is highlighted: by default the top elite of the first species. Lines go from it to what its sensors read: its nearest apple, the two nearest foxes, the nearest point on the fence and its nearest neighbor. If it dies, the highlight moves to the next-ranked living critter of its species. `h` cycles through the species, then turns the highlight off.
- **Playback keys.** Space pauses and resumes, `+` and `-` change the speed between ×0.25 and ×8, and `r` restarts the round from tick 0.
- **HUD.** The HUD names what is playing (`gen 25`, `gen 25 (ok)`, `best mix`), and says when playback is paused or not at ×1.
- `farm snapshot` accepts the same `--run`, `--gen`, `--level`, `--best` and `--seed` options, so replays can be checked without a window.

## Capabilities

### New Capabilities

- `skill-levels`: the five levels of a run: how their generations are chosen, the `levels/` files, when training writes them, and the `farm levels` command.
- `generation-replay`: building a round to watch from a run (a generation, a level, or the best mix), its default and chosen seeds, which critters are a generation's elites, the order the highlight follows, reproducing the training results, and the errors for a run that cannot be replayed.

### Modified Capabilities

- `farm-viewer`: `watch` and `snapshot` take `--run` with `--gen`, `--level` or `--best`; the `levels` subcommand; the star over elites, the highlighted critter and its sensor lines in the drawing order; the playback keys; what the HUD shows; the missing-mode error now names `--run`.
- `critter-senses`: the points each sensor reads (nearest apple, two nearest foxes, fence point, nearest neighbor) can be reported, so the viewer draws exactly what the brain senses. The 16 inputs do not change.
- `training-runs`: the run directory also holds `levels/`.
- `evolution-loop`: `farm train` prints the generation chosen for each level before the time per round.

## Impact

- New code: `src/farm/levels.py` (choosing and writing the levels, numpy only), `src/farm/replay.py` (building a replay from a run, no pygame), plus tests.
- Changed code: `sim/senses.py` (the sensed targets, shared with `sense`), `sim/world.py`, `evolution.py` (the elites' ranking, shared with breeding; writing the levels at the end of training), `runs.py` (reading `metrics.csv`), `render/frame.py` (star, sensor lines, highlight ring, HUD), `app.py` (playback state, keys, replays), `cli.py`, `README.md`.
- Docs: PRD §7 and §8 and the S5 and S6 entries in `docs/SLICES.md` describe the levels and the new meaning of `--best`. S6 keeps the reference run's `levels/` along with `best.npz` and `metrics.csv`.
- Existing runs: a run trained in S4 has no `levels/`. `farm levels --run <dir>` creates them. `--gen` works on it as is.
- No new dependencies.
