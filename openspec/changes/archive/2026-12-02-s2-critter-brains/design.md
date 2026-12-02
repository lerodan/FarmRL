# Design

## Context

See proposal.md for why this slice comes next and specs/ for the required behavior. Facts from the S1 code that shape the approach:

- `World` (`src/farm/sim/world.py`) holds apples in fixed-capacity arrays and splits the round seed into named random streams. New streams must be appended to `_STREAMS`, so a seed's apples do not change.
- `config.py` is frozen dataclasses validated in `__post_init__`, with errors that start with the parameter name. `sim/` imports `config`; `config` imports nothing from the project.
- Dependencies point one way: `cli → app → render → sim → config`. A subprocess test proves `farm.sim` never loads pygame.
- `FrameRenderer.render(world)` draws a full-resolution frame shared by the window and `farm snapshot`; `fit_sprite` crops transparent margins and fits an image to a square.
- The animal sprites are 284 px front-facing faces (emoji style), not top-down bodies. Rotated with the heading they would appear upside down.
- S4's budget is 3 s for one 2700-tick round. A throwaway prototype of this slice's tick (senses, batched forward pass, movement, collision, eating) for 120 living critters ran in about 0.5 ms per tick on the development machine, about 1.3 s per round.

## Goals / Non-Goals

**Goals:**
- Keep the brain a farm-agnostic numpy module whose code reads like the forward-pass equations, because S9 puts that code on a slide.
- Express every critter rule as a function over whole arrays, so that one tick has no per-critter Python loop and tests can check each rule on hand-placed arrays.
- Fix the interfaces S3 and S4 build on: the world takes genomes per species, sensing already accepts fox positions, and each critter's index stays stable for the whole round.

**Non-Goals:**
- Foxes, catches, the round end condition and round results (S3). In this slice a world simply runs until the window closes.
- The genetic algorithm, fitness and saving genomes (S4).
- Sensor lines, a highlighted critter and the brain view (S5, S7).
- Performance work beyond keeping the tick vectorized. S4 measures the round time.

## Decisions

### 1. Module layout and the brain boundary

```
src/farm/
  neuro/              # knows nothing about the farm: imports numpy only
    brain.py          # Architecture, genome <-> weights, forward pass, random genomes
  sim/
    critters.py       # critter state, spawning, and the per-tick rules (move, push apart, eat, drain)
    senses.py         # the 16 inputs, one pure function
    world.py          # composes them in tick order
```

`sim` may import `neuro`; `neuro` must never import `farm.sim`, `farm.config`, `farm.render` or pygame. A subprocess test imports `farm.neuro.brain`, draws genomes, runs a forward pass, and checks `sys.modules`, the same technique S1 uses for the headless check. S4 adds `neuro/genetic.py` under the same rule.

Alternative: a separate top-level package (`src/neuro/`). It would make the boundary physical, but it adds a second package for one module; the import test enforces the rule just as well.

### 2. Brain: plain functions over stacked arrays

- `Architecture(inputs, hidden, outputs)`, a frozen dataclass with `genome_size`. The farm builds it as `(16, config.brain.hidden, 2)`. The brain module has no defaults of its own that refer to the farm.
- `Weights(w1, b1, w2, b2)`, stacked per individual with shapes `(n, inputs, hidden)`, `(n, hidden)`, `(n, hidden, outputs)`, `(n, outputs)`.
- `unflatten(arch, genomes)` slices the `(n, genome_size)` array and reshapes each slice. These are views, not copies. `flatten(weights)` concatenates them back. The genome layout (spec `critter-brain`) is row-major `w1`, then `b1`, `w2`, `b2`, so the slices need only reshapes and no transposes.
- `forward(weights, inputs)` is two lines, the same as on the slide:

  ```python
  hidden = np.tanh(np.einsum("ni,nih->nh", inputs, w1) + b1)
  return np.tanh(np.einsum("nh,nho->no", hidden, w2) + b2)
  ```

- Genes are `float32`, the storage size PRD §7 assumes. Inputs are cast to `float32` for the forward pass; positions and energy stay `float64`.

`einsum` over `matmul`: the index string names each axis (n individuals, i inputs, h hidden, o outputs), which explains the batching on a slide. Both run in microseconds at this size.

### 3. Generation-0 initialization: every gene from N(0, 0.5)

PRD §6.3 leaves the scheme to this change. Every gene, biases included, is drawn independently from a normal distribution with standard deviation `config.brain.init_std` (default 0.5).

Why this scale works for a 16 → 16 → 2 network: a critter typically senses 4 present targets (3 values each, sin² + cos² = 1 plus a proximity near 0.9) and its energy, so the sum of squared inputs is about 8. A hidden pre-activation then has standard deviation of about 0.5 · √(8 + 1) ≈ 1.5, and the output layer sees about the same. tanh at that scale is partly saturated, so generation-0 critters differ a lot: some spin, some run straight, some barely move. That is the behavior the S2 demo shows, and it gives selection something to choose from in S4.

Alternatives:
- Xavier/Glorot scaling (σ = 1/√fan-in, 0.25 here). Outputs stay near 0, so most critters would move at half speed with little turning and look alike.
- Zero biases. Without a bias, a critter's behavior depends only on its inputs, and critters in similar places behave alike.

The fixed σ does not adapt if the hidden layer size changes. That is accepted; `init_std` is configurable.

### 4. Genomes come in per species; the world never draws them

`World(config, seed, genomes=None)`. `genomes` maps each species name to a `(count, genome_size)` array, in the order of `config.critters.species`. The world validates names, counts and genome size, and raises `ConfigError` naming the species and the expected shape. S4's genetic algorithm keeps one population per species, so it can pass its populations straight in.

`--random` mode gets its genomes from a helper in `sim/critters.py` that builds the farm's `Architecture` and calls `random_genomes` with a generator seeded from the round seed through its own `SeedSequence` entropy (not one of the world's spawned children). The same `--seed` then gives the same brains and the same round, and the brains do not shift any of the round's streams. In S4, generation-0 genomes come from the run seed instead.

### 5. Critter state: one row per critter, stable for the whole round

Critters are stored as parallel arrays, rows in genome order (species in blocks: 40 birds, then 40 rabbits, then 40 mice):

| Array | Shape, dtype | Notes |
| --- | --- | --- |
| `species` | `(n,)` int8 | index into `config.critters.species` |
| `pos` | `(n, 2)` float64 | |
| `heading` | `(n,)` float64 | radians, wrapped to [-π, π) |
| `energy` | `(n,)` float64 | in ticks of life left |
| `alive` | `(n,)` bool | |
| `apples_eaten` | `(n,)` int32 | |
| `death_tick` | `(n,)` int32 | -1 while alive |
| `death_cause` | `(n,)` int8 | `DeathCause.NONE` or `STARVED`; S3 adds `CAUGHT` |
| `speed`, `energy_per_apple`, `max_energy` | `(n,)` float64 | expanded once from the species table |

Dead critters keep their row and are excluded by the `alive` mask. Row `i` is always genome `i`, which is what S4 needs to map results back to genomes. Computing on 120 rows, some dead, costs little; compacting the arrays would add re-indexing for a small gain.

Energy is stored in ticks (seconds × 30) and drained by exactly 1.0 per tick. With the default whole-second values, starvation ticks are exact (300, 600 and 1050). Draining 1/30 s per tick in floating point would accumulate rounding error and could shift a death by one tick. The world exposes energy in seconds and as a fraction of the maximum for the sensors, the HUD and the gauges.

The world without genomes has no critter arrays at all, and its step runs only the clock and the apples, exactly as in S1.

### 6. Spawning: a jittered grid over the courtyard

The courtyard is divided into a grid of cells as close to square as possible with at least as many cells as critters (13 × 10 cells of about 42 × 40 units for 120 critters). A random permutation assigns critters to cells, so the species are mixed; each critter is placed uniformly at random inside its cell, at least one body radius from the cell's edges, so its whole body stays inside the cell and therefore inside the courtyard. The heading is uniform in [-π, π). Draws come from a new `"critters"` stream appended to `_STREAMS`.

(Changed during implementation: the plan was to grid a courtyard shrunk by one body radius. Keeping each body inside its own cell already keeps it inside the courtyard, so the shrink was redundant and only took room away from the random offset inside each cell.)

No two bodies can overlap at tick 0, and spawning costs one vectorized draw. The grid shape comes from one pure function in `config.py`, used both by `FarmConfig` validation (a cell smaller than a body diameter raises "critters do not fit in the courtyard") and by spawning. `config.py` is the only module both can import without a cycle.

Alternatives:
- Uniform positions, letting soft collision separate them. Bodies would overlap at tick 0.
- Rejection sampling. Positions look less regular, but the number of attempts depends on the seed, and near capacity it can fail for some seeds and not others.

### 7. Senses: one pure function, no trigonometry per target

`sense(pos, heading, alive, energy_fraction, apples, foxes, interior, diagonal) -> (n, 16) float32`. Coordinates follow the screen: x grows right, y grows down, heading 0 points to +x, and a positive heading change turns clockwise on screen. A target's offset `(dx, dy)` is rotated into the critter's frame with `local_x = dx·cos h + dy·sin h` and `local_y = -dx·sin h + dy·cos h`. Then `cos(angle) = local_x / d` and `sin(angle) = local_y / d`, with no `atan2`. Because a positive angle means "to the right" and a positive turn output turns right, steering toward a target is a positive weight from its sin input to the turn output, an easy point to make on a slide.

- Nearest apple and nearest other critter: one broadcast distance matrix each (`n × apple slots` and `n × n`), with inactive slots, dead critters and the diagonal set to infinity before `argmin`. A row whose minimum is infinite has no target.
- Foxes: the function already takes a `(k, 2)` array of fox positions and picks the two nearest. S2 passes an empty array, so both fox sensors read as absent. S3 only has to pass its foxes.
- Fence: distances to the four sides of the interior rectangle; the nearest side gives the target point (the critter's projection onto that side).
- Absent targets read `(0, 0, 0)`. Rows of dead critters are computed and ignored.

### 8. Movement, fence, collision

- Move: `heading += turn · max_turn`, wrapped; `pos += throttle · speed · (cos h, sin h)`; then clip the position to the interior shrunk by the body radius. Walls do not change the heading, so a critter pressing into the fence slides along it if its heading has a component along the wall.
- Collision: one pass per tick over the `n × n` matrix of living pairs. Each critter moves by the sum of half of each overlap, along the unit vector from the other critter's center to its own. Coincident centers use a fixed fallback direction: the lower index moves toward -x, the other toward +x. Clip to the interior again afterwards.

One pass does not separate a dense crowd completely, but critters move at most 8 units per tick and the remainder is resolved on the next ticks. In a throwaway check, a pair separated exactly in one pass, and 20 critters dropped at random in a 100 × 100 square overlapped by at most 0.4 units after 30 passes (0.006 after 60), over 200 random seeds.

Alternatives: iterate until no overlap remains each tick (costs several passes per tick for no visible gain), or a spatial hash (not worth it for 120 bodies, where the full matrix has 14,400 entries).

### 9. Eating: nearest wins, resolved with sorting

After collision, compute the `n × apple slots` distance matrix. A pair counts when the apple is active, the critter is alive with energy below its maximum, and the distance is at most body radius + apple radius. Each critter's candidate is its nearest such apple. Then sort the candidate pairs by apple, distance, and critter index (`np.lexsort`) and keep the first pair for each apple (`np.unique(..., return_index=True)`). Winners gain `min(energy + gain, max)` and one apple eaten; the won slots go to `World.remove_apples`. Losers eat nothing that tick, as the spec requires, even if they touch another apple, which keeps the rule a single vectorized pass instead of a matching problem.

### 10. Tick order in `World.step`

```
if critters:
    inputs  = sense(...)                    # state at the start of the tick
    outputs = forward(weights, inputs)
    move(...); push_apart(...)
    eat(...)
    energy[alive] -= 1
    starve: alive & energy <= 0 → dead, death_tick = tick + 1, cause STARVED
tick += 1
spawn apples (unchanged from S1)
```

A death is stamped with the tick the step completes, so a bird that never eats starves at tick 300 after 300 steps. The apple schedule is unchanged: spawns still fall on ticks 4, 8, 12 and so on.

### 11. Rendering

- Sprites: `bird.png`, `rabbit.png` and `mouse.png` become required assets, loaded through `fit_sprite` into a 28 × 28 square (the body diameter), drawn upright and centered on the critter. The sprites are front-facing faces, so rotating them with the heading would turn them upside down.
- Heading marker: a small dark triangle on the edge of the body, pointing along the heading. It makes turning visible without rotating the face.
- Energy gauge: a bar about 24 × 4 units, a few units above the sprite, on a translucent dark background. The fill width is the energy fraction, and its color moves from red through yellow to green as the fraction grows. Each gauge is drawn on one small translucent surface that is refilled and blitted once per critter. (Changed during implementation: the plan was one full-frame transparent overlay, but that means clearing and alpha-blending 2150 × 1200 pixels every frame, while the small bars touch about 100 pixels each.) `FrameRenderer` gets a `show_gauges` flag; the watch loop toggles it on `g`.
- Draw order: background, apples, critters, heading markers, gauges, HUD.
- Pixel format: the background and the frame are 32-bit RGB with no alpha channel (`opaque_surface` in `render/background.py`). (Changed during implementation, after the user watched the first window: on macOS the window surface has per-pixel alpha, and S1's `Surface().convert()` inherited an alpha channel. Blitting sprites into it left alpha bytes of 0, so copying the frame to the window made the farm transparent: a black background, with every moving critter leaving a trail. The bug was already in S1, but with only static apples nothing showed it. The dummy driver used by tests and snapshots has no alpha channel, so tests reproduce the mechanism with a surface that has per-pixel alpha.)
- HUD: `hud_text` gains an optional sequence of `(species, alive)` pairs and appends ` · bird 40 · rabbit 38 · mouse 40`. Without critters the text is exactly the S1 text.

### 12. Command line

The mode group gains `--random` next to `--empty` for both `watch` and `snapshot`. `app.watch_empty` and `app.snapshot_empty` become `app.watch(config, mode, seed, scale)` and `app.snapshot(config, mode, seed, ticks, out)`, which build the world for the mode and share the existing loop. The window caption names the mode and seed. `README.md` documents the new mode.

### 13. Configuration

New frozen dataclasses in `config.py`, validated like the S1 ones:

- `SpeciesConfig(name, sprite, speed, energy_per_apple_s, max_energy_s)`: positive values; errors name the species, for example `critters.species[rabbit].speed: must be positive, got 0`.
- `CritterConfig(per_species=40, radius=14.0, max_turn=0.2, species=(bird, rabbit, mouse))`: unique species names, at least one species.
- `BrainConfig(hidden=16, init_std=0.5)`.
- `FarmConfig` gains `critters` and `brain`, plus the cross-field check that the critters fit in the courtyard (decision 6).

### 14. Testing

Tests follow the specs, one file per capability, as in S1:

- `test_brain.py`: genome sizes, layout positions, round trip, the three forward-pass cases, batch equals one at a time, the initialization statistics and seeding, and the subprocess independence check.
- `test_senses.py`: every hand-placed scene in the `critter-senses` spec, calling `sense` on small arrays.
- `test_critters.py`: species defaults, genome count validation, spawn bounds, spacing and mixing, movement, the fence, collision, eating and its conflicts, the energy cap, starvation ticks, dead critters, records, and "eating just in time".
- Brain outputs are controlled with genomes whose only non-zero genes are the output biases: `tanh(0) = 0` exactly, and `tanh(±20)` rounds to exactly ±1 in float32. That gives exact turn and throttle values without mocking the brain.
- `test_world.py`, `test_config.py`, `test_render.py`, `test_app.py` and `test_headless.py` gain the modified scenarios: determinism with critters, apples unchanged by critters, invalid species, too many critters, sprite count and size, gauge colors, critters over apples, HUD with species, `snapshot --random`, the missing-mode message, and the missing sprite.

## Risks / Trade-offs

- [Proximity uses the world diagonal, so near targets all read close to 1: the nearest apple is typically about 90 units away, which reads 0.96] → Direction (sin, cos) carries most of what steering needs, and evolution can scale weights. If S6 finds that critters cannot judge distance, it can change the normalization (for example, a sensing range) inside `sense` alone.
- [Random brains look too alike, or too many critters spin in place] → `init_std` is configurable; check by watching and with snapshots during implementation.
- [The jittered grid looks regular at tick 0] → Critters scatter within the first second; check a snapshot at tick 0. If it is distracting, shrink the margin inside each cell.
- [A single collision pass leaves small overlaps in dense crowds] → Measured above: they disappear within a few ticks. Sprites are 28 units wide, so overlaps under one unit are not visible.
- [Senses and collision recompute an `n × n` matrix twice per tick] → Measured after implementation (task 3.8), headless, best of 3 seeds, 2700 ticks: 0.93 s with random generation-0 critters (most starve early), and 1.44 s with all 120 critters kept alive for the whole round (0.53 ms per tick). Both fit S4's 3 s budget with room for S3's foxes. S4 profiles before optimizing.
- [Upright sprites hide the heading] → The heading marker.
- [A float32 forward pass could differ across machines] → Replays (S5) run on the same machine as training. Within one machine, numpy gives identical results for identical inputs.

## Migration Plan

`World(config, seed)` keeps its signature and S1 behavior, so the S1 tests run unchanged. Only internal names change: `app.watch_empty` and `app.snapshot_empty` become `app.watch` and `app.snapshot`, with their tests updated. Nothing is persisted yet, so there is no data to migrate.

## Open Questions

Both were settled by eye from `--random` snapshots at ticks 0, 90 and 600 during implementation:

- Size, offset and colors of the gauge and the marker? **Kept as first drawn.** The gauge is 24 × 4 units, 3 units above the body, on a dark background at alpha 150, filled at alpha 230 from red (215, 48, 39) through yellow (250, 200, 50) to green (40, 170, 70). The marker is a dark triangle that sticks 5 units out of the body and is 7 deep and 8 wide. Both read clearly at full size without hiding the faces.
- Species color or one dark color for the marker? **One dark color.** The face already tells the species apart; a colored marker on the yellow bird would disappear.

The jittered grid (decision 6) is visible as loose rows at tick 0, as expected, and is gone by tick 90, so the margin inside each cell was left as it is.
