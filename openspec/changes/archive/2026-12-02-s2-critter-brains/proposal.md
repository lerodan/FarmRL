# Proposal

## Why

After slice S1 the farm has a fence and apples but nothing lives on it. Slice S2 adds the agents: critters of three species that sense their surroundings, decide with their own neural network, move, eat and starve. Every later slice depends on this. Foxes (S3) need prey to chase, and the genetic algorithm (S4) needs genomes to evolve and a brain that turns them into behavior. Building the brain now, apart from the farm, also proves PRD goal G7 early: the network does not depend on the game it plays.

## What Changes

- Species configuration with the PRD §4.3 defaults: bird, rabbit and mouse, each with its own speed, energy per apple, maximum energy reserve and sprite. Shared settings: 40 critters per species, a body radius of 14 and a maximum turn rate of 0.2 rad per tick.
- A brain module that does not import the farm: a fixed 16 → 16 → 2 network with tanh activations, a 306-gene genome that maps to and from the weight matrices, a batched forward pass for every critter in one numpy call, and the generation-0 initialization scheme (PRD §6.3 leaves this choice to this change).
- Critters in the simulation: species, position, heading, energy, alive flag, apples eaten, and the tick and cause of death. They spawn in the central courtyard with the species mixed.
- The 16 egocentric sensors from PRD §5.1. The two fox sensors read "nothing" until S3 adds foxes.
- Movement from the turn and throttle outputs, clamped inside the fence, and soft collision that pushes overlapping critters apart, across species.
- Eating: a hungry critter that touches an apple eats it, a critter with a full reserve leaves the apple on the field, and energy never goes above the species maximum. Energy drains by one second per second, and a critter whose energy reaches zero starves.
- `farm watch --random` and `farm snapshot --random`: 120 critters with random brains, drawn with their species sprites, each with an energy gauge above it (toggled with `g` in the window). The HUD adds the number of critters alive per species.
- `farm watch --empty` and `farm snapshot --empty` keep working as before.

## Capabilities

### New Capabilities

- `critter-brain`: the neural network every critter uses: its fixed architecture, the genome layout and its mapping to weights, generation-0 initialization, the batched forward pass, and its independence from the farm.
- `critter-senses`: what a critter perceives each tick: the 16 egocentric inputs, their order and encoding, and the value of a sensor whose target does not exist.
- `critters`: the critters' bodies and lives: species parameters, spawning, movement from brain outputs, staying inside the fence, soft collision, eating, energy, starvation, and the per-critter records of a round.

### Modified Capabilities

- `simulation-core`: determinism now covers critters and their genomes; the headless check now runs a world with critters and brains; the single configuration now also holds the species, critter and brain parameters from PRD §4.3 and §5.
- `farm-viewer`: a new `--random` mode for `watch` and `snapshot`; critters and their energy gauges are drawn; the HUD shows critters alive per species; the usage error for a missing mode names both modes.

## Impact

- New code: `src/farm/neuro/` (the brain, numpy only), `src/farm/sim/critters.py` and `src/farm/sim/senses.py`, plus their tests.
- Changed code: `config.py` (species, critter and brain settings), `sim/world.py` (critters in the world and in each tick), `render/assets.py` (critter sprites become required files), `render/frame.py` (critters, gauges, HUD), `app.py` and `cli.py` (the `--random` mode), and `README.md`.
- `World(config, seed)` keeps working and gives a farm without critters. `World(config, seed, genomes)` adds critters. The apples of a seed are the same with or without critters at tick 0.
- No new dependencies.
