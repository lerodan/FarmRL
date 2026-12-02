# Design

## Context

See proposal.md for why this slice comes next and specs/ for the required behavior. Facts from the S2 code that shape the approach:

- `World.step()` (`src/farm/sim/world.py`) runs the critter phase in order: sense, one batched forward pass, `act`, `push_apart`, `eat`, `drain`, then spawns apples. Sensing passes `NO_FOXES`, an empty `(0, 2)` array, to `sense()`, which already picks the two nearest of any number of foxes.
- Critter rules are functions over whole arrays in `sim/critters.py`. `push_apart(pos, alive, radius, low, high)` is generic: it knows nothing about critters except a mask, a radius and clamp bounds. `eat()` resolves "each seeker takes its nearest target in reach; each target goes to the nearest seeker going for it; ties to the lower row" with `argmin`, `lexsort` and `np.unique`.
- `DeathCause` has `NONE` and `STARVED`; `Critters.drain()` writes `alive`, `death_tick` and `death_cause`.
- `FarmLayout.openings` already holds the four corner-opening centers, in the order top-left, top-right, bottom-left, bottom-right.
- The round seed is split into named streams in `_STREAMS`; new streams may only be appended.
- `app.watch` steps the world once per frame forever; `app.snapshot` steps it N times. Both share `FrameRenderer.render(world)`.
- `assets/fox.png` exists, a 284 px front-facing face like the critter sprites.
- One 2700-tick round of the S2 tick costs about 1–1.5 s on the development machine; S4's budget is 3 s.

## Goals / Non-Goals

**Goals:**
- Keep every fox rule a function over whole arrays, testable on hand-placed positions, with no per-fox Python loop.
- Give S4 one call, `play_round(config, seed, genomes)`, whose result holds per-critter arrays in genome order, so fitness per species is a slice.
- Keep S2 behavior reachable: a configuration with zero foxes and no early end behaves exactly as S2 did.

**Non-Goals:**
- Fox balance. S3 uses the PRD defaults and reports what a generation-0 round looks like; tuning is S6.
- Fox turn-rate limits, per-fox target spreading, or smarter fox AI (PRD open questions, S6 if needed).
- The genetic algorithm, multiple rounds per generation, and saving results (S4).
- Sensor lines and a highlighted critter (S5).

## Decisions

### 1. Module layout

```
src/farm/sim/
  foxes.py     # Foxes state + rules: walk_in, chase, catch (pure functions over arrays)
  critters.py  # + DeathCause.CAUGHT, Critters.kill(), nearest_pairs() shared with foxes
  world.py     # foxes in the tick, the end of the round, EndReason
  round.py     # RoundResult, round_result(world), play_round(config, seed, genomes)
```

`round.py` imports `world.py`, never the reverse, so the end condition lives in `World` and `round.py` only collects results and drives a headless round. `foxes.py` imports `critters.py` for `nearest_pairs` and `push_apart`.

Alternative: the end condition in `round.py`, called by `World`. That creates an import cycle (`play_round` needs `World`) or a late import. The condition is a few lines; keeping it in `World` is simpler.

### 2. Configuration

Two new frozen sections on `FarmConfig`, validated like the others (errors start with the parameter name):

- `FoxConfig(count=4, radius=20.0, speed=5.0, grace_s=3.0, rest_s=1.0)`: `count >= 0`, `radius > 0`, `speed > 0`, `grace_s >= 0`, `rest_s >= 0`.
- `RoundConfig(max_ticks=2700, end_alive=2)`: the round ends when every species has at most `end_alive` critters alive. `max_ticks > 0`, `end_alive >= 0`.

Grace and rest are converted to whole ticks with `round(seconds * ticks_per_second)`: 90 and 30 by default. Seconds in the config match the PRD tables; ticks in the state match the spec's tick-level scenarios.

### 3. Fox state

`Foxes` holds parallel arrays, one row per fox, in fox order:

- `pos (k, 2)`: starts at `layout.openings[i % 4]`.
- `entry (k, 2)`: `np.clip(opening, low, high)`, where `low`/`high` are the interior shrunk by the fox radius, (70, 70) to (2080, 1130). Clipping the opening onto the fox bounds gives the corner of the bounds next to each opening.
- `inside (k,) bool`: set when the fox reaches its entry point.
- `rest (k,) int`: ticks of rest left.

A world without genomes has `foxes = None`. A configuration with zero foxes gives a `Foxes` with zero rows, and every rule handles empty arrays, so the tick has no special case.

### 4. Fox phase within a tick

The full order is the `round-lifecycle` requirement "Order within a tick". The fox part, for the tick that the step produces (`t = tick + 1`), is skipped entirely while `t <= grace_ticks`. After that:

1. `active = rest == 0`, taken once at the start of the phase.
2. Active foxes that are not inside walk toward their entry point; those that reach it are marked inside. Active foxes that were already inside chase. A fox that arrives this tick starts chasing on the next one, as the spec requires.
3. `push_apart(fox.pos, fox.inside, fox.radius, low, high)`: the S2 function, reused with the fox mask, radius and bounds. Resting foxes that are inside are pushed too.
4. Catches, for active foxes only, inside or still entering.
5. `rest[~active] -= 1`, then `rest[catchers] = rest_ticks`.

With this bookkeeping a fox that catches at tick t is inactive for ticks t+1 to t+30 and active again at t+31, which is the spec's "Resting after a catch".

Chasing: one `(foxes, critters)` distance matrix with dead critters set to `inf`; `argmin` per fox gives the nearest living critter, ties to the lower genome row. Each fox moves `min(speed, distance)` along the line to its target and is clipped to the fox bounds. A fox with no living target, or at distance 0, does not move. Walking in uses the same "move toward a point, at most `speed`" helper.

### 5. One matching rule for eating and catching

Eating and catching are the same problem: seekers (critters, foxes) each take their nearest target (apples, critters) within reach; each target goes to the nearest seeker going for it; ties go to the lower seeker row; losers get nothing. S2's `eat()` already implements it inline. S3 extracts it into `nearest_pairs(seeker_pos, target_pos, reach) -> (seekers, targets)` over index arrays, and both `eat()` and `catch()` call it. The S2 eating tests keep guarding the extraction.

Alternative: a second, fox-specific implementation. It would duplicate the subtle tie-breaking, and the two could drift apart.

### 6. Deaths

`DeathCause.CAUGHT = 2`. A new `Critters.kill(rows, tick, cause)` writes `alive`, `death_tick` and `death_cause`; `drain()` and the catch step both use it. Because catches run before eating, a caught critter is already dead when `eat()` filters on `alive`, so it neither eats nor blocks another critter's apple. Because catches also run before the drain, a critter on its last tick of energy that is caught dies caught.

### 7. Senses

`World.sense()` passes `foxes.pos` (every fox, waiting or inside) instead of `NO_FOXES`, which is removed. A world with zero foxes passes the `(0, 2)` array, so the fox inputs read as absent exactly as in S2. `senses.py` does not change.

### 8. End of the round

`World` gains `end_tick: int | None`, `end_reason: EndReason | None` and the property `round_over`. `EndReason` is an `IntEnum`: `FEW_LEFT`, `TICK_CAP`. A private `_check_end()` runs at the end of `__init__` and at the end of every `step()`:

- no critters (the empty farm): never ends;
- every species has at most `end_alive` alive: `FEW_LEFT`;
- otherwise, `tick >= max_ticks`: `TICK_CAP`.

The species condition is checked first, so a round in which both hold at the same tick reports `FEW_LEFT`, matching the spec ("a round that has not ended by the species condition ends at the cap").

`step()` raises `RoundOverError` (a `RuntimeError` whose message says the round is over and at which tick) before touching any state when `round_over` is true.

Alternative: let `step()` be a no-op after the end. A silent no-op would let a caller run a 2700-tick loop on a round that ended at tick 400 and never notice; an error makes the contract explicit, and the spec asks for it.

### 9. Round results

```python
@dataclass(frozen=True)
class RoundResult:
    end_tick: int
    end_reason: EndReason
    names: tuple[str, ...]  # species names, index = species id
    species: np.ndarray  # (n,) int8, genome order
    ticks_alive: np.ndarray  # (n,) int, death tick or end tick
    apples_eaten: np.ndarray  # (n,) int
    outcome: np.ndarray  # (n,) int8, Outcome values

    def of_species(self, name) -> slice: ...
```

`Outcome` is an `IntEnum` `SURVIVED = 0`, `STARVED = 1`, `CAUGHT = 2`, numerically equal to `DeathCause` (`NONE` becomes survived), so the conversion is a cast and a test pins the equality. Arrays rather than a list of records, because S4 ranks each species by fitness with array operations, and species are contiguous blocks in genome order, so `of_species` is a slice.

`round_result(world)` builds it from a finished world and raises if the round is not over. `play_round(config, seed, genomes)` creates the world, steps until `round_over`, and returns `round_result(world)`. It never imports pygame.

### 10. Randomness

Foxes use no randomness: positions start at fixed openings and every rule is deterministic with fixed tie-breaks. `_STREAMS` does not change, so every S2 seed spawns the same apples and critters as before.

### 11. Rendering and the app

- `fox.png` joins the required assets and is fitted to `2 * fox radius` (40 px) with the existing `fit_sprite`, drawn upright with no marker and no gauge.
- Draw order: background, apples, critters, foxes, gauges, HUD. Gauges stay above foxes so a critter's gauge is readable when a fox is close.
- `hud_text` gains the death counts and the end state: `tick 812 · 27.1 s · apples 85/110 · bird 2 · rabbit 2 · mouse 2 · starved 70 · caught 44 · round over: few critters left` (or `round over: tick cap`). The empty farm's HUD is unchanged.
- `watch` keeps its frame loop and event handling but calls `step()` only while the round is not over, so the last frame stays on screen with the HUD saying why, until Esc or close. The empty farm never ends, so its behavior is unchanged.
- `snapshot` stops stepping when the round is over and writes that frame.

### 12. Testing approach

- Fox rules are tested as functions on hand-placed arrays (chase, walk in, catch, nearest_pairs) and through small worlds with constant-output genomes (S2's `constant_genomes` helper) where a whole tick matters: grace period, walking in, resting, tick order.
- Spec numbers are checked exactly: arrival at (70, 70) at tick 103, catch at x = 95 when cornering, 15-unit push against the fence.
- The round tests use tiny populations and thresholds to reach each end reason quickly; one test plays a default generation-0 round with `play_round` and checks 120 results and an end at or before 2700.

## Risks / Trade-offs

- [S2 tests change meaning silently: with foxes on by default, a test that expected a starvation may now see a catch, and `per_species=1` worlds end at tick 0] → The S2 test helpers (`small_config`, the no-apples starvation configs, the sensor "farm without foxes" checks) set `FoxConfig(count=0)` and `RoundConfig(end_alive=0)` explicitly, and the tasks list each one. Their assertions do not change.
- [Generation-0 balance is extreme: foxes may catch nearly everyone within seconds, or rounds may always hit the cap] → Not a goal of this slice. The last task measures round length and deaths by cause over several seeds and reports them, as input for S6.
- [Foxes pile up in a corner chasing a cornered critter and push each other through the fence] → `push_apart` clips to the fox bounds after pushing, so no fox leaves the interior; leftover overlap is resolved over the next ticks, as for critters.
- [Round cost grows] → The fox phase is a (4 × 120) distance matrix and a 4-body push per tick, negligible next to the forward pass. Measured (task 4.4): `play_round` for default generation-0 rounds, seeds 0–4, took 0.47–0.53 s per round (0.39–0.41 ms per tick; rounds ended at ticks 1144–1383). A round that ran to the 2700-tick cap would take about 1.1 s, well within S4's 3 s budget.
- [Arrays in `RoundResult` are mutable] → `round_result` returns copies, so changing a result never changes the world, and vice versa.

## Migration Plan

- No data or file formats exist yet, so there is nothing to migrate outside the tests.
- S2 tests that depend on a farm without foxes or a world that never ends get explicit `FoxConfig(count=0)` / `RoundConfig(end_alive=0)` in their configuration; tests that hold for any farm keep the defaults and now cover foxes too.
- Rollback is reverting the slice's commit; the S2 spec requirement "Order within a tick" returns with it.

## Open Questions

- How long a default generation-0 round lasts and how deaths split between starvation and foxes. It is measured at the end of the slice and only informs S6; it does not change these specs or tasks.

  Measured (task 7.1), default configuration, `play_round` with `random_population(config, seed)`:

  | Seed | End tick | Reason | Starved | Caught (bird / rabbit / mouse) | Survived | Apples eaten |
  | --- | --- | --- | --- | --- | --- | --- |
  | 0 | 1245 | few critters left | 55 | 63 (4 / 23 / 36) | 2 | 142 |
  | 1 | 1171 | few critters left | 50 | 66 (11 / 20 / 35) | 4 | 200 |
  | 2 | 1144 | few critters left | 60 | 58 (8 / 19 / 31) | 2 | 133 |
  | 3 | 1227 | few critters left | 51 | 64 (6 / 21 / 37) | 5 | 156 |
  | 4 | 1383 | few critters left | 58 | 59 (6 / 18 / 35) | 3 | 177 |

  Every generation-0 round ends by the species condition, at 38–46 simulated seconds, well before the cap. Deaths split about evenly between starvation and foxes. Foxes catch mostly mice and rabbits: birds starve first (10 s of reserve), and the slower species are left for the foxes. No species is wiped out by foxes alone, so the scoring signal (ticks alive) has spread in every species, which is what S4 needs.
