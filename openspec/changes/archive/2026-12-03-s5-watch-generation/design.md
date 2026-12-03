# Design

## Context

See proposal.md for why and specs/ for the required behavior. Facts from the S1–S4 code that shape the approach:

- `runs.py` imports numpy and `config` only. `load_run(path)` gives `Run` with `config`, `seed`, `generations_saved`, `generation(n) -> SavedGeneration` (genomes per species as they played, fitness, `round_seeds`, and per-round `ticks_alive`, `apples_eaten`, `outcome`) and `best() -> SavedBest`. `.npz` files are written to a temporary name and renamed into place.
- `evolution.breed` seeds species `s` of generation `g` with `default_rng([run_seed, BREEDING_SALT, g, s])`, and `neuro.genetic.next_generation` draws the ranking's tie-break keys first from that generator. So `rank(fitness, <the same fresh generator>)` gives exactly the order the genetic algorithm used, and its first E entries are the elites in `best.npz` and at the head of the next generation.
- `World(config, seed, genomes)` is fully determined by its inputs. `play_round` on a saved generation's genomes and first round seed reproduces the saved results (test `test_a_generation_file_is_enough_to_replay_it`).
- `sim/senses.py` finds each target (`_nearest`, `_fence`, the neighbor argmin) and encodes it in one function, `sense`. The positions of the targets are not exposed.
- `app.py` has one loop for `watch` (one tick per frame at 30 fps, stops stepping when the round is over) and a `snapshot`. Both build the world from a mode string (`build_world(config, mode, seed)`). `handle_events(pygame, renderer)` handles Esc, window close and `g`.
- `FrameRenderer.render(world)` draws background, apples, critters with heading markers, foxes, gauges and a one-line HUD built by `hud_text(...)`. The draw functions return the rectangles they drew, which the tests use.
- The local run `runs/20261202-190544_s4-check` (50 generations, S4 defaults) has no `levels/`. Its `metrics.csv` gives the levels 0, 18, 25, 40, 49 under the rule in `specs/skill-levels`.

## Goals / Non-Goals

**Goals:**
- One object, a replay, describes what a window or snapshot plays: configuration, genomes, seed, label, elites and rank order. Every watch mode (`--empty`, `--random`, `--run`) builds one, so the window, snapshots and S8's recorder share a single code path.
- Draw exactly what the brain senses. The sensor lines come from the same target search as the inputs, not from a second implementation.
- Stars mark exactly the genomes the genetic algorithm selected, by reusing its ranking rather than re-deriving "best" from fitness.
- Choosing and saving the levels needs neither the simulation nor pygame.

**Non-Goals:**
- The brain view (S7), video recording (S8), and evaluation over many seeds (S6).
- Marking the levels apart in the best mix: only the elites wear a mark (a decision made with the user).
- A single-step key while paused, seeking, or a timeline.
- Changing what training saves per generation, or how it ranks and breeds.

## Decisions

### 1. Module layout

```
src/farm/
  levels.py         # LEVELS, choose_levels(mean_fitness), write_levels(run, generations): numpy + runs only
  replay.py         # Replay and its builders; highlight_row(); no pygame
  evolution.py      # + breeding_rng(), ranking(); breed() uses them; train() writes the levels
  runs.py           # + Run.mean_fitness() from metrics.csv, Run.level(name), load_generation_file(path)
  sim/senses.py     # find_targets() + encoding; sense() = encode(find_targets())
  sim/world.py      # + World.sensed_targets(row)
  render/frame.py   # + Overlay, draw_highlight(), draw_sensor_lines(), draw_stars(); hud_text() label, paused, speed
  app.py            # Playback, handle_events(), watch(replay), snapshot(replay)
  cli.py            # --run/--gen/--level/--best, --seed default per mode, `farm levels`
```

`levels.py` does not import `evolution` (which will import `levels` to write them at the end of training), and `replay.py` does not import pygame, so a headless test can build and play every replay. `farm levels` and `farm train` never load pygame, which the existing subprocess check is extended to cover.

Alternative: put the levels in `runs.py`. The level rule is a post-hoc reading of the learning curve, not part of the run file format, and it will be tuned on its own (S6 may revisit the window or the targets).

### 2. Choosing the levels

```python
LEVELS = ("dumb", "medium", "ok", "good", "best")
TARGETS = (0.25, 0.5, 0.75)  # medium, ok, good
HALF_WINDOW = 4  # generations on each side of g in the moving average


def choose_levels(mean_fitness: np.ndarray) -> tuple[int, ...]:
    """mean_fitness: (species, generations) from metrics.csv. Returns 5 generation numbers."""
```

- `S` is a centered moving average with the window clipped at both ends of the run, computed with cumulative sums. The baseline is the raw `M(0)` (generation 0 is the `dumb` level itself, so it is not smoothed), and the top is `S(last)`.
- Per species, `progress = (S - M[0]) / (S[-1] - M[0])`, kept only when `S[-1] > M[0]`. The run's progress is the mean over the kept species, so a fast species does not hide a slow one. Then `medium/ok/good = argmax(progress >= t)`. The run's progress at the last generation is exactly 1, so every target is reached, and the three levels never go backwards.
- With no species kept, the levels fall back to `round(t * last)`.
- The input is the `mean_fitness` column of `metrics.csv`, not the generation files: it is the same number (tests check it in S4), and reading 300 `.npz` files to recompute a mean is wasted work.

Alternatives, discussed with the user: generations at fixed fractions of the run (simple, but when learning saturates early, `ok`, `good` and `best` look alike), and a separate generation per species (better calibrated, but the level's population never played together, so its replay would not reproduce training). Ranking critters inside one generation was rejected: they are mostly siblings of the same elites, and the ones that die early were usually unlucky, not dumb.

### 3. Level files

- `levels/1_dumb.npz` to `levels/5_best.npz` are byte copies of the chosen generation files, written to a temporary name and renamed into place like every `.npz` of a run. Reading one uses the same loader as a generation file (`load_generation_file`), so a level is a `SavedGeneration`.
- `write_levels` checks that all five generations are saved before it writes anything, so `--gens` with a bad value changes no file.
- `farm train` calls it once at the end, also after Ctrl+C when at least one generation finished, then prints `levels: dumb 0, medium 8, ok 15, good 23, best 50`. The last generation is the last row in `metrics.csv`, which is written after the generation file and `best.npz`, so it always names a complete generation.
- Five copies cost about 750 KB per run, small enough to keep the reference run's levels in the repo in S6.

### 4. The elites: the genetic algorithm's own ranking

```python
def breeding_rng(run_seed: int, generation: int, species_index: int) -> np.random.Generator: ...


def ranking(config, run_seed, generation, fitness) -> dict[str, np.ndarray]:
    """Per species, genome indices best first, as next_generation ranked them."""
```

`breed` uses `breeding_rng`, so both always agree. The elites of a replayed generation are `ranking(...)[name][:elites]`. Tests pin the agreement two ways: the elites of generation g equal the first E genomes of generation g + 1, and the elites of the last generation equal `best.npz`.

Alternative: `argsort(-fitness)`. Critters alive at the end of a round tie at the end tick, often more than E of them, so a plain sort would star different critters from the ones the genetic algorithm kept.

### 5. The replay

```python
@dataclass(frozen=True, eq=False)
class Replay:
    config: FarmConfig  # the run's, from config.json
    seed: int
    genomes: dict[str, np.ndarray] | None  # None: the empty farm
    label: str | None  # "gen 25", "gen 25 (ok)", "best mix"; None for --random and --empty
    caption: str  # window title, e.g. "Farm — s4-check: gen 25 (ok), seed 2203…"
    elite: np.ndarray  # (n,) bool, genome order
    rank: np.ndarray  # (n,) int, position in the species' rank order, 0 first

    def new_world(self) -> World: ...


def empty(config, seed) -> Replay: ...
def random_brains(config, seed) -> Replay: ...  # rank = genome order, no elites
def generation(run, n: int | Literal["last"], seed=None) -> Replay: ...
def level(run, name, seed=None) -> Replay: ...
def best_mix(run, seed=None) -> Replay: ...
def highlight_row(world, replay, species: int | None) -> int | None: ...
```

- `highlight_row` returns the living row of that species with the lowest `rank`, or None. Calling it every frame makes the highlight pass on by itself when a critter dies, with no state to keep.
- `rank` and `elite` are in genome order, which is also row order in `Critters`, so they index the world's arrays directly.
- Errors (`ReplayError`, a `ValueError`): no `config.json`; a generation not in `generations_saved` (the message gives the saved range); no `levels/` (the message gives the `farm levels --run DIR` command). The CLI prints them as `farm: error: ...` and exits 1 before checking assets or opening a window.

### 6. The best mix

- Per species, `share = per_species // 5` critters from `good`, `ok`, `medium` and `dumb`, and `per_species - 4 * share` from `best` (8 each by default).
- From `best`: its elites in rank order (as many as fit), then the rest drawn without replacement from its other genomes. From each other level: `share` genomes drawn without replacement from all of its genomes. Each draw uses `default_rng([run.seed, MIX_SALT, level_index, species_index])`, so the same run always gives the same mix.
- Rows within a species: `best`, `good`, `ok`, `medium`, `dumb`, each level's drawn genomes sorted by that level's rank. `rank` is the row position, so the `best` elites come first. Only the `best` elites are marked as elites.
- Seed: the `best` level's first round seed. The mix's results are not training results, and nothing compares them to saved ones.
- Two levels may be the same generation in a short run, so the same genome may appear twice. That is harmless, and the spec's "none repeated" holds within the `best` share.

### 7. Sensed targets

```python
@dataclass(frozen=True)
class Targets:  # each field: (offset (n, 2), distance (n,)); an absent target has distance inf
    apple: tuple
    fox_1: tuple
    fox_2: tuple
    fence: tuple
    neighbor: tuple


def find_targets(pos, alive, apples, foxes, interior) -> Targets: ...
def sense(...) -> np.ndarray:  # same signature and values as today
    targets = find_targets(...)
    ...  # encode each target, then energy
```

`World.sensed_targets(row) -> dict[str, tuple[float, float] | None]` returns the target points of one critter, `position + offset`. It reads the current state, which is what the frame shows and what that critter will sense at the start of the next tick, so the lines always agree with the picture. The extra target search per frame is one 120 × 120 distance pass, well under a millisecond.

Alternative: a separate "nearest thing" search in the renderer. It would drift from the senses the first time either changed, and the lines exist to show what the brain sees.

### 8. Drawing

- `FrameRenderer.render(world, overlay: Overlay | None = None)`. `Overlay` holds the label, the `elite` mask, the highlighted row, `paused` and `speed`. Without an overlay the frame is exactly as today, so the S1–S4 renderer tests stand.
- Layers (spec `farm-viewer`, "Drawn farm"): ..., foxes, highlight ring and sensor lines, gauges, stars, HUD.
- Ring: a 3 px magenta `(225, 30, 200)` circle of radius `body + 6` around the highlighted critter. (A white ring was planned; the ground tiles are nearly white, so it vanished in the first snapshots.)
- Lines: 2 px from the critter's center to each target point, longest first, so where two lines overlap the nearer target's stays visible. Apple red `(225, 50, 50)`, foxes orange `(255, 140, 0)` (the second fox 1 px), fence dark gray `(70, 70, 70)` (light gray was invisible on the ground), neighbor cyan `(60, 200, 255)`. `draw_sensor_lines` returns the segments it drew, for the tests.
- Star: a five-pointed gold polygon `(255, 205, 40)` with a dark outline, 20 px wide (16 px read too small in a window scaled to a laptop screen), rendered once at load time, centered above the gauge's slot (whether gauges are shown or not), and blitted once per living elite. `draw_stars` returns the rectangles.
- HUD: `hud_text(..., label=None, paused=False, speed=1.0)` prepends the label and appends `paused` and `×{speed:g}` when it is not 1.

### 9. Playback

```python
SPEEDS = (0.25, 0.5, 1.0, 2.0, 4.0, 8.0)


@dataclass
class Playback:
    paused: bool = False
    speed_index: int = 2  # ×1
    species: int | None = 0  # selected for the highlight; None = off
    restart: bool = False  # set by r, cleared by the loop

    @property
    def speed(self) -> float: ...
    def frame_plan(self) -> tuple[int, float]:  # (ticks per frame, frames per second)
```

- `frame_plan`: at ×1 and above, `speed` ticks per frame at 30 fps; below ×1, 1 tick per frame at `30 × speed` fps. Integer ticks per frame need no accumulator, and every speed plays the same sequence of `World.step` calls. When the machine cannot render 30 fps, playback is just slower ("when the computer keeps up" in the spec).
- `handle_events(pygame, renderer, playback) -> bool` (quit). Space toggles `paused`. `+` is matched on `K_PLUS`, `K_EQUALS`, `K_KP_PLUS` or `event.unicode == "+"`, and `-` on `K_MINUS`, `K_KP_MINUS` or `"-"`, so it works on US and ABNT2 layouts alike. `h` cycles `0 → 1 → … → last → None → 0`. `r` sets `restart`. `g` and Esc are unchanged.
- Loop: handle events → on restart, `world = replay.new_world()` → unless paused or over, step up to `ticks_per_frame` times (stopping at the round's end) → render with the overlay → flip → `clock.tick(fps)`.
- `snapshot(replay, ticks, out)` uses the same `Overlay` with the default `Playback`, so a snapshot shows what the window shows at that tick.

### 10. Command line

- The mode group becomes `--empty | --random | --run DIR`, still required, so argparse's own error lists all three. `--gen N|last`, `--level {dumb,medium,ok,good,best}` and `--best` are a second mutually exclusive group, not required. After parsing, `parser.error` covers "`--run` without one of them" and "one of them without `--run`".
- `--seed` defaults to None and resolves to 0 for `--empty` and `--random`, and to the saved seed for a replay.
- `farm levels --run DIR [--gens A,B,C,D,E]`: the value parser accepts exactly five comma-separated integers ≥ 0 or `last`.
- The watch help epilog lists the keys: space, `+`/`-`, `r`, `h`, `g`, Esc.

### 11. Testing approach

- Levels: unit tests on synthetic `(species, generations)` arrays for each scenario in `specs/skill-levels`, then a small training run (design S4 §10's small configuration) for the files, an interrupted run, and the `farm levels` command in a subprocess.
- Replays: a small configuration with 10 critters per species (so the best mix takes 2 per level), elites 2, parent pool 4, tick cap 400. Each `generation-replay` scenario is a headless test. The reproduction tests play `replay.new_world()` to the end and compare it with `round_result`.
- Senses: the hand-placed scene, absent targets, and `encode(find_targets) == sense` on a default world after 300 ticks. The existing senses tests must pass unchanged.
- Drawing: the rectangles and segments returned by the draw functions (stars at tick 0, a killed elite, `--random`, lines to the hand-placed targets, no apple line), one pixel check for stars over a fox, and `hud_text` strings.
- Playback: posted key events for every key, `frame_plan` at each speed, "same round at every speed" by stepping two worlds in chunks of 1 and 8 and comparing their state at each common tick, and restart giving a world equal to a new one.
- CLI: subprocess tests for usage errors, replay errors (no window opens), and `snapshot --run DIR --gen last`.

## Risks / Trade-offs

- [One round per generation is noisy, so the generation chosen for a level may have had an unusually lucky or unlucky round: in the S4 run, the rabbits' mean fitness was 1014 at generation 25 and 693 at generation 40] → The moving average picks the generation by the trend, not by its own round. `--seed` replays the same brains in other rounds, `--gens` overrides the choice, and S6 may raise rounds per generation.
- [Equal weight per species: a species that barely learns (birds in S4, 387 → 441) adds noisy progress] → Species that do not gain at all are left out. S6's goal of 3× per species makes every species' curve meaningful. Until then, `--gens`.
- [The stars depend on `next_generation` drawing the tie-break keys before anything else] → Two tests pin it (elites equal the head of the next generation and `best.npz`). A change to the genetic algorithm's draw order fails them at once.
- [The best mix puts generations together that never played together] → Intended: it is a showcase of the elites against every level, not a training round. Its HUD label says `best mix`, and nothing compares it to saved results.
- [Old runs have no levels] → `--gen` works on them. `farm levels --run DIR` creates the levels, and the error for `--level` and `--best` says so.
- [The window may not keep up with ×8 at full resolution] → Simulation ticks are under 1 ms each. If drawing is the bottleneck, playback is slower than the label says, which the spec allows.

## Integration check: generation 0 against generation 49

Measured on `runs/20261202-190544_s4-check` (task 7.2). Both replays, played headless with their saved seeds, reproduce the saved results exactly (ticks alive, apples eaten and outcome of all 120 critters). `farm levels` gives 0, 18, 25, 40, 49, as computed while planning.

| Species | Alive at 300 / 900 / 1500, gen 0 | Alive at 300 / 900 / 1500, gen 49 | Apples per critter | Mean life (ticks) |
| --- | --- | --- | --- | --- |
| Bird | 14 / 3 / round over | 27 / 3 / 0 | 1.52 → 4.05 | 387 → 445 |
| Rabbit | 35 / 6 / round over | 36 / 11 / 3 | 1.50 → 3.45 | 621 → 777 |
| Mouse | 38 / 8 / round over | 39 / 35 / 16 | 0.85 → 6.83 | 701 → 1649 |

Generation 0's round ends at tick 1114, with few critters left; generation 49's reaches the 2700-tick cap. In the snapshots, generation 0's field fills up with uneaten apples (78/110 at tick 300, 110/110 at tick 900), and many critters stand pressed against the fence. Generation 49 keeps the field almost bare (5/110 and 19/110): the critters forage. Mice gain the most and gather in groups. Birds and rabbits gain less, as S4 measured; making every species learn clearly is S6's job.

## Migration Plan

Additive for files and commands. Behavior changes on purpose: `farm train` also writes `levels/` and prints a levels line before the timing line; `farm --help` lists `levels`; the watch usage error names `--run`; `handle_events` takes a playback state. Tests that pin the old output are updated: help, missing mode, training files, and the `g`/Esc key tests. Run `farm levels --run runs/20261202-190544_s4-check` to give the S4 run its levels. Rollback is reverting the slice's commit.

## Open Questions

- S8 records milestone generations (default 0, 10, 50, last). Recording the five levels instead may tell the story better; S8 decides, and nothing here depends on it.
