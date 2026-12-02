# Farm

A neuroevolution proof of concept. Critters of three species live on a fenced farm, eat apples and flee foxes. Each critter has its own small neural network, and a genetic algorithm breeds the best survivors of every round into the next generation. The goal is to teach how reinforcement learning works through videos of the critters evolving.

- What the POC must do and why: [docs/PRD.md](docs/PRD.md)
- Delivery order, slice by slice: [docs/SLICES.md](docs/SLICES.md)

Current state: slice S3. Critters of three species sense, think with random neural networks, move, eat, starve and get caught by four scripted foxes. A round ends on its own and reports how long each critter lived; evolution comes in a later slice.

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
| `src/farm/neuro/` | The critter brain in plain numpy. It knows nothing about the farm. |
| `src/farm/sim/` | Headless simulation in pure numpy: layout, apples, critters, senses, foxes (`foxes.py`), and the round and its results (`round.py`, with `play_round`). It never imports pygame. |
| `src/farm/render/` | pygame rendering. It reads the simulation and never changes it. |
| `src/farm/app.py` | The watch window and headless snapshots |
| `src/farm/cli.py` | The `farm` command |
| `assets/` | Tiles and sprites |
| `openspec/` | One OpenSpec change per slice |
