# Farm

A neuroevolution proof of concept. Critters of three species live on a fenced farm, eat apples and flee foxes. Each critter has its own small neural network, and a genetic algorithm breeds the best survivors of every round into the next generation. The goal is to teach how reinforcement learning works through videos of the critters evolving.

- What the POC must do and why: [docs/PRD.md](docs/PRD.md)
- Delivery order, slice by slice: [docs/SLICES.md](docs/SLICES.md)

Current state: slice S5. Critters of three species sense, think with neural networks, move, eat, starve and get caught by four scripted foxes. A round ends on its own and scores each critter by how long it lived, and `farm train` evolves the networks over generations, one genetic algorithm per species. Any saved generation, or one of a run's five skill levels, can be replayed in a window, with stars over the elites and the highlighted critter's sensor lines.

## Setup

Requires [uv](https://docs.astral.sh/uv/). It installs Python 3.12 and the dependencies into `.venv/`:

```sh
uv sync
```

## Commands

Watch the farm with apples only, in a window that fits your screen. Close the window or press Esc to quit:

```sh
uv run farm watch --empty
uv run farm watch --empty --seed 7 --scale 0.5
```

Watch one round with 120 critters (40 birds, 40 rabbits, 40 mice) with random generation-0 brains. Four foxes wait in the corner openings for 3 seconds, then walk in and chase the nearest critter; after each catch a fox rests for one second. The critters wander, bump into each other, and some eat, but most starve or get caught: nobody has evolved yet. The round ends when every species is down to 2 critters or fewer, or after 90 simulated seconds (2700 ticks); the window then stops on the last frame until you close it. The HUD shows the tick, the apples, the critters alive per species, the deaths by cause, and why the round ended. One critter is highlighted, with lines to what its sensors read (see [Watching a run](#watching-a-run) for the keys):

```sh
uv run farm watch --random
uv run farm watch --random --seed 3
```

Write one rendered frame to a PNG, without opening a window. Useful to check visuals from a script. With `--random`, the snapshot stops early if the round ends before `--ticks`:

```sh
uv run farm snapshot --empty --ticks 300 --out out/frame.png
uv run farm snapshot --random --ticks 90 --out out/critters.png
```

`--seed` picks the round seed (default 0); with `--random` it also picks the brains. The same seed always produces the same round.

## Training

Evolve the critters headless for N generations (the evolution loop, PRD §3 Terms). Each generation plays a round, scores every critter by its ticks alive, and each species breeds its next generation from its own best: the top 2 are copied unchanged, children come from two parents in the top 8, by uniform crossover and Gaussian mutation:

```sh
uv run farm train --generations 50 --name first
uv run farm train --generations 300 --name long --seed 3
```

It prints one line per species per generation, then the time per round:

```text
gen    0  bird    best  1114.0  mean   387.2  median   300.0  apples  1.52  caught   5  starved  34  ticks  1114
```

`best`, `mean` and `median` are the species' fitness (ticks alive); `apples` is the mean apples eaten per critter; `caught` and `starved` count the deaths by cause; `ticks` is the round length. Generation 0 uses the same brains as `farm watch --random --seed <seed>`, and the same seed always produces the same run. Ctrl+C stops a run; every finished generation stays saved.

At the end, the run picks its five skill levels and prints them, then the time per round:

```text
levels: dumb 0, medium 18, ok 25, good 40, best 49
```

Each run writes a directory under `runs/` (git-ignored; `--runs-dir` changes it):

```text
runs/20261202-143005_first/
  config.json               every parameter used, the run seed, generations and name
  metrics.csv               one row per generation per species, the columns above
  generations/gen_0000.npz  each species' genomes as they played, their fitness, the round
                            seeds, and every critter's result in every round
  best.npz                  the top 2 genomes of each species in the last generation
  levels/1_dumb.npz         the five skill levels, each a full copy of one generation file
  ...
  levels/5_best.npz
```

### Skill levels

A run of 300 generations is too many to browse, and its `generations/` folder takes about 45 MB. The five skill levels are a small fixed set of brains, from clueless to evolved, that can be kept on their own (about 150 KB each):

| Level | Generation |
| --- | --- |
| `dumb` | 0: random brains |
| `medium` | the first generation whose learning progress reaches 25% |
| `ok` | ... reaches 50% |
| `good` | ... reaches 75% |
| `best` | the last generation; its elites are the genomes in `best.npz` |

Learning progress follows each species' mean fitness, smoothed over the 4 generations on each side, from its generation-0 value (0%) to its smoothed value at the last generation (100%), averaged over the species that gained. The levels are spaced by what the critters learned, not by time: if a run learns most of what it will in its first 60 generations, `ok` and `good` come from those. With one round per generation, a single generation can be lucky or unlucky, which the smoothing keeps from choosing the level.

`farm train` writes the levels when it ends, also after Ctrl+C. `farm levels` writes them again, for a run trained before levels existed, or picks the five generations by hand (`last` is the last saved generation):

```sh
uv run farm levels --run runs/20261202-143005_first
uv run farm levels --run runs/20261202-143005_first --gens 0,5,12,30,last
```

## Watching a run

Replay any saved generation of a run, with the run's own configuration. By default it plays the generation's saved round seed: exactly the round it was scored on in training, with the same deaths at the same ticks. `--seed` plays the same brains in another round:

```sh
uv run farm watch --run runs/20261202-143005_first --gen 0
uv run farm watch --run runs/20261202-143005_first --gen last
uv run farm watch --run runs/20261202-143005_first --gen last --seed 7
```

Replay one of the five [skill levels](#skill-levels) the same way, or the best mix: a round in which each species fields 8 critters from each level (the `best` level's 2 elites, 6 of their siblings, and 8 each from `good`, `ok`, `medium` and `dumb`), to see how the elites do against every level:

```sh
uv run farm watch --run runs/20261202-143005_first --level ok
uv run farm watch --run runs/20261202-143005_first --best
```

What the window shows:

- A gold star over each elite: the top 2 of each species in that generation's ranking, which the genetic algorithm copies unchanged into the next generation. In the last generation they are the genomes in `best.npz`. In the best mix, only the `best` level's elites wear one.
- One highlighted critter in a magenta ring, by default the top elite of the birds, with a line to each target its sensors read: its nearest apple (red), the two nearest foxes (orange), the nearest point on the fence (dark gray) and its nearest neighbor (cyan). If it dies, the highlight moves to the next-ranked living critter of its species.
- The HUD starts with what is playing (`gen 25`, `gen 25 (ok)` or `best mix`) and ends with `paused` and the speed when they apply.

| Key | Action |
| --- | --- |
| space | pause and resume |
| `+` / `-` | double or halve the speed, from ×0.25 to ×8 |
| `r` | restart the round from tick 0 (also after it ended) |
| `h` | highlight the next species; after the mice, nobody; then the birds again |
| `g` | show or hide the energy gauges |
| Esc | quit |

`farm snapshot` takes the same `--run`, `--gen`, `--level`, `--best` and `--seed` options, and draws the stars and the highlighted bird:

```sh
uv run farm snapshot --run runs/20261202-143005_first --gen last --ticks 300 --out out/last.png
```

## Development

```sh
uv run pytest
uv run ruff check
uv run ruff format --check
```

Code layout:

| Path | Contents |
| --- | --- |
| `src/farm/config.py` | Every tunable parameter, with the PRD defaults |
| `src/farm/neuro/` | The critter brain (`brain.py`) and the genetic algorithm (`genetic.py`), in plain numpy. They know nothing about the farm. |
| `src/farm/sim/` | Headless simulation in pure numpy: layout, apples, critters, senses, foxes (`foxes.py`), and the round and its results (`round.py`, with `play_round`). It never imports pygame. |
| `src/farm/render/` | pygame rendering. It reads the simulation and never changes it. |
| `src/farm/evolution.py` | The evolution loop: the farm as an environment, round seeds, breeding each species |
| `src/farm/runs.py` | The run directory: writing it after each generation, and loading it back |
| `src/farm/levels.py` | Choosing a run's five skill levels and saving them in `levels/` |
| `src/farm/replay.py` | What a window or snapshot plays: a generation, a level, the best mix, random brains or the empty farm, with its elites and rank order |
| `src/farm/app.py` | The watch window with its playback keys, and headless snapshots |
| `src/farm/cli.py` | The `farm` command |
| `assets/` | Tiles and sprites |
| `openspec/` | One OpenSpec change per slice |
