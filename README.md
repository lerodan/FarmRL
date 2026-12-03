# Farm

A neuroevolution proof of concept. Critters of three species live on a fenced farm, eat apples and flee foxes. Each critter has its own small neural network, and a genetic algorithm breeds the best survivors of every round into the next generation. The goal is to teach how reinforcement learning works through videos of the critters evolving.

- What the POC must do and why: [docs/PRD.md](docs/PRD.md)
- Delivery order, slice by slice: [docs/SLICES.md](docs/SLICES.md)

Current state: slice S4. Critters of three species sense, think with neural networks, move, eat, starve and get caught by four scripted foxes. A round ends on its own and scores each critter by how long it lived, and `farm train` evolves the networks over generations, one genetic algorithm per species. Replaying a trained generation comes in the next slice.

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

Watch one round with 120 critters (40 birds, 40 rabbits, 40 mice) with random generation-0 brains. Four foxes wait in the corner openings for 3 seconds, then walk in and chase the nearest critter; after each catch a fox rests for one second. The critters wander, bump into each other, and some eat, but most starve or get caught: nobody has evolved yet. The round ends when every species is down to 2 critters or fewer, or after 90 simulated seconds (2700 ticks); the window then stops on the last frame until you close it. The HUD shows the tick, the apples, the critters alive per species, the deaths by cause, and why the round ended. Press `g` to show or hide the energy gauges:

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

Each run writes a directory under `runs/` (git-ignored; `--runs-dir` changes it):

```text
runs/20261202-143005_first/
  config.json               every parameter used, the run seed, generations and name
  metrics.csv               one row per generation per species, the columns above
  generations/gen_0000.npz  each species' genomes as they played, their fitness, the round
                            seeds, and every critter's result in every round
  best.npz                  the top 2 genomes of each species in the last generation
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
| `src/farm/app.py` | The watch window and headless snapshots |
| `src/farm/cli.py` | The `farm` command |
| `assets/` | Tiles and sprites |
| `openspec/` | One OpenSpec change per slice |
