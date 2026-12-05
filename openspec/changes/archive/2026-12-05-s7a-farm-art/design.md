# Design

## Context

See proposal.md for why and specs/ for the required behavior. Facts from the code and the prototypes that shape the approach:

- `render/background.py` builds the static farm once per `FrameRenderer`: 50 × 50 sketch tiles (grass in 4 random turns, a decoration layer at `render.decoration_density`, the stone courtyard, the wall rotated per side) on a white "paper" fill, from `render.decoration_seed` (7). `render/assets.py` loads every tile scaled to 50 × 50 and fits the sprites (`fit_sprite`). `frame.py` copies the background under every frame, then draws apples, critters, foxes, ring and lines, gauges, stars, the HUD and the brain overlay.
- `FarmLayout.from_config(world)` (sim) gives `tile_size` 50, `interior` (50, 50)–(2100, 1150), `courtyard` (800, 400)–(1350, 800) and the four corner `openings`. Critters are clamped to the interior, so no opening ever lets them out.
- `sim/foxes.py`: `Foxes` puts fox i at `openings[i % 4]` at tick 0, with its entry point `clip(opening, low, high)`, the nearest point of the area a fox's center may cover. `hunt` returns at once during the grace period (tick ≤ 90). After it, foxes walk in, chase, push apart and catch, and every 600th tick after the grace period `arrive()` appends a new fox at the next opening. Senses, catching, pushing and drawing all read `Foxes.pos`, so a fox not in it is neither sensed nor drawn.
- `FarmConfig.from_dict` rejects unknown keys, with one exception: a `foxes` section without `new_fox_every_s` loads with none, so runs saved before new foxes play as trained. Every saved run holds `render.decoration_density`.
- `runs/` (git-ignored) holds the S4 check, three reference attempts and `runs/tuning/`, whose numbers the S6 tuning log (archived S6 design) records. `tests/test_reference.py` checks that `reference/config.json` equals `FarmConfig()` and that its `best` level replays its saved results.
- In S6, 300 generations with 1 round per generation took about 13 minutes (25.5 with 2 rounds, experiment #38), and up to 6 trainings ran at a time with single-threaded numpy. The accepted configuration met ×3 on both confirmation seeds, with the bird the weakest species (×3.03 to ×3.33).
- The new art (`assets/new-assets/`) is four 1254 × 1254 PNGs whose "solid" pixels have alpha 250–254, with background-removal halos around them. `grass.png` has a green square at about (79, 79)–(1174, 1174), `dirty.png` a dirt square at about (157, 157)–(1097, 1097). `fence.png` is one segment, two posts and two rails, side view, about 1094 × 519 at (79, 453). `gate.png` is a closed double gate between two posts with rail stubs, about 1179 × 439 at (38, 461).
- An earlier session prototyped the look in six steps without touching the project (`out/visual/n1.png` … `n6.png`, git-ignored; scripts in `/private/tmp/claude-501/-Users-lerodan-Dev-POCs-Farm/a5ade640-5205-4a35-9677-8b9de28b159c/scratchpad/visual/proto3.py`, which may be cleared). Tiling the grass art (n1, n2) showed a visible repeat even when mirrored, so n3 to n6 paint the lawn and the dirt from smooth noise in the art's colors, and use the art itself only for the grass tufts, the fence and the gate. The user picked n6. Every number below comes from it, except the gate's animation, prototyped in this session (`gate_open_small.png` in this session's scratchpad).
- n6 measured 0.25 s to build the background and 1.25 ms to draw a frame, shadows included, on this machine.

## Goals / Non-Goals

**Goals:**
- Reproduce n6 in the renderer, with the numbers recorded here so the prototype scripts are not needed.
- Foxes come in through the gate one at a time, while every run saved before this change replays and evaluates exactly as it was trained.
- Keep the background a pure function of the layout, the assets and `render.decoration_seed`, and the gate's state a pure function of the tick and the fox arrivals: the same pixels for a given tick in every window, snapshot and video.
- Keep fence and gate placement testable without reading pixels.
- A retrained `reference/` that meets criterion S1 again.

**Non-Goals:**
- Changing how foxes chase, catch, rest or push each other.
- Letting critters through the gate: the area inside the fence does not change.
- A new gate image. The animation uses the one image (decision 11).
- Tuning anything but the fox parameters (decision 13).
- Animating the lawn (swaying grass, moving shadows), or new critter, fox or apple sprites.
- Exact pixel identity with `n6.png`: the random draws are split per layer (decision 3), so tufts and patches land elsewhere with the same look.

## Decisions

### 1. Module layout

```
src/farm/
  config.py           # foxes.entry, foxes.entry_gap_s; older runs load with corners;
                      # RenderConfig without decoration_density
  sim/layout.py       # from_config(world, entry): the gate or the corner openings
  sim/foxes.py        # arrival_ticks(); foxes arrive one at a time; hunt() split around the grace period
  sim/world.py        # passes config.foxes.entry to the layout
  render/assets.py    # new REQUIRED_FILES; crop the fence, the gate and the tufts from the art
  render/ground.py    # new: smooth_noise, paint, lawn(size, rng, tufts), dirt(size, rng)
  render/background.py  # render_background: lawn, courtyard, fence_plan + fence, gate posts, vignette
  render/gate.py      # new: gate_openness(tick, arrivals), the gate's leaf sprites
  render/frame.py     # gate leaves, shadows before each kind of sprite, HUD pill
```

`ground.py` holds the texture painting (numpy plus pygame surfaces); `background.py` composes the static layers and owns the geometry. `fence_plan(layout, entry, fence_size, gate_size)` returns where every fence segment and the gate go, as rectangles, so tests check the spec's placement scenarios without pixels. `gate.py` keeps the gate's timing pure (`gate_openness`) and separate from its drawing.

### 2. Assets

| File in `assets/` | From | Use |
| --- | --- | --- |
| `grass.png` | `new-assets/grass.png` (replaces the sketch tile) | Source of the grass tufts |
| `dirt.png` | `new-assets/dirty.png` | Source of the courtyard's colors; not loaded |
| `fence.png` | `new-assets/fence.png` | Fence segment |
| `gate.png` | `new-assets/gate.png` | The gate's posts and its two leaves |

`REQUIRED_FILES` becomes `grass.png`, `fence.png`, `gate.png`, `apple.png` and `fox.png`, plus the species sprites. `Assets` loses `grass`, `floor_plants`, `plants` and `courtyard` and gains `tufts` (a tuple of sprites), `fence` and `gate`. The sketch tiles are deleted, and `assets/new-assets/` is removed once its four files are moved.

Cropping uses fixed boxes measured from the art, in source pixels: fence (79, 453, 1094, 519), gate (38, 461, 1179, 439). The fence box matters beyond the crop: within it, each post is 252 pixels wide and the two post centers are 839 apart (at 126 and 965), which `fence_plan` uses to share posts. Within the gate box, the leaves' hinges are at x = 232 and 948 and they meet at x = 590 (decision 11). The fence is scaled to 44 pixels tall (93 × 44), the gate to 56 (150 × 56, exactly the three gate tiles), so the gate's posts stand a little taller than the fence's.

Tufts are three boxes of `grass.png`: (818, 148, 152, 98), (180, 425, 135, 95), (712, 525, 135, 92). Each becomes a one-color sprite, RGB (119, 182, 48), whose alpha comes from how dark each pixel is: with `ground` the 90th and `blade` the 3rd percentile of the box's luminance, alpha = clip((ground − 4 − lum) / (ground − 4 − blade) × 1.3, 0, 1). Each is scaled to 17 and to 21 pixels wide, keeping proportions: 6 tuft sprites.

Alternative: crop and scale the art once into small committed PNGs. Rejected: the user's art stays the single source, and cropping at load costs a few milliseconds.

Alternative: find the crop boxes from the alpha channel (alpha ≥ 250). Rejected: the halos and the 250–254 alpha make the box shift by a few pixels between files, and the post and hinge positions are measured against one fixed box.

### 3. Lawn and dirt (`ground.py`)

`smooth_noise(size, scale, rng)` blurs white noise with a Gaussian of σ = scale / 2 pixels (in the frequency domain, with `numpy.fft`), then normalizes it to zero mean and unit variance. `paint(size, base, layers)` fills `base`, then for each (field, threshold, color) blends in the color with weight clip((field − threshold) / 0.06, 0, 1), which gives patches with soft, slightly blobby edges.

| | Lawn (2150 × 1200) | Dirt (courtyard, 550 × 400) |
| --- | --- | --- |
| Base | (155, 209, 80) | (201, 149, 100) |
| Patch field | f = noise(85) + 0.4 noise(30), renormalized | f = noise(70) + 0.4 noise(25), renormalized |
| Darker patches | f > 1.0 → (145, 201, 73) | f > 0.7 → (192, 140, 92) |
| Lighter patches | −noise(60) > 1.7 → (162, 214, 87) | −noise(45) > 1.5 → (209, 158, 110) |
| Small ovals | w·h // 40000 = 64, 14–29 × 8–15 px, (145, 201, 73) | w·h // 2500 = 88 dots, 5–12 × 4–8 px, (182, 130, 84) |
| Sprites | w·h // 9000 = 286 tufts, random tuft, half mirrored | 12 pebbles, at least 20 px from the edge |

A pebble is a light top ellipse (196, 188, 182) over a darker underside (150, 136, 124) 2 pixels lower, in three sizes: 14 × 10, 11 × 8 and 16 × 11. The dirt patch is cut to a rounded rectangle (corner radius 28) and gets a 3-pixel rim of (120, 80, 40) at alpha 120.

Randomness: one generator per layer, `np.random.default_rng([render.decoration_seed, k])` with k = 0 for the lawn and 1 for the dirt, so changing one layer's drawing never moves the other's patches. n6 used one generator for both; the look is the same, the positions differ.

Alternative: tile the grass and dirt art (n1, n2). Rejected by the prototypes: the repeat shows, mirrored or not, at every tile size tried.

### 4. Fence and gate placement (`background.py`)

`fence_plan` lays segments along runs, each from one end to the other with posts shared: with s the art scale (44 / 519) and h = 126 s ≈ 10.7 half a post, n = round((length − 2h) / (839 s)) segments, spread evenly so that the first starts at the run's start and the last ends at its end (the segment is 93 pixels long). Neighboring segments overlap by one post, within a pixel or two: the run's ends are fixed, so the spacing cannot match the art's exactly. Top and bottom runs have their top at y = 3 and y = 1153 (centered in the 50-pixel ring); the side runs are the segment turned 90°, counterclockwise on the left and clockwise on the right (posts' tops facing out), at x = 3 and x = 2103. The gate always stands centered on x = 1075, bottom aligned with the bottom fence: (1000, 1141)–(1150, 1197).

| Run | `gate` (default): closed corners | `corners`: corner gaps, as in n6 |
| --- | --- | --- |
| Top | x from 25 − h to 2125 + h | x from 50 to 2100 |
| Bottom, left of the gate | x from 25 − h to the gate's left edge + 8 | x from 50 to the gate's left edge + 8 |
| Bottom, right of the gate | x from the gate's right edge − 8 to 2125 + h | x from the gate's right edge − 8 to 2100 |
| Left and right | y from 25 − h to 1175 + h | y from 44 to 1156 |

With the gate, every corner gets a post centered on the corner tile's center, where the top or bottom run ends over the side run's end; the side runs are drawn first, so the top and bottom runs' posts cap the corners. With the corners, the runs stop short of the corner tiles (the sides by 6 pixels into them), so the corner centers, where those foxes stand, stay clear. The 8-pixel overlaps tuck the bottom fence's end posts behind the gate's posts. The background draws the fence, then the gate's posts and rail stubs; the leaves are drawn per frame (decision 11).

### 5. Layer order and vignette

`render_background`: lawn, then the dirt patch blitted at `layout.courtyard`, then the fence, then the gate's posts, then the vignette. The vignette multiplies every pixel by 1 − 0.15 × clip((d − 0.55) / 0.85, 0, 1)^1.6, where d is the distance from the center in units of the half width and half height (0 at the center, 1 at the middle of each edge). The corners darken by 15 %, the middle of each edge by about 5 %, the center not at all. The white "paper" fill goes away: the lawn covers every pixel. The gate's leaves, drawn over the background each frame, are darkened by the vignette's factor at the gate's center (about 0.95), so they match the posts beside them.

### 6. Shadows (`frame.py`)

A shadow is a filled ellipse of (25, 35, 15), 0.85 × the body width by max(4, 0.30 × the body width), padded by 6 pixels and blurred with `pygame.transform.gaussian_blur` (radius 3). `FrameRenderer` builds three once:

| Kind | Width | Alpha | Center below the sprite's center |
| --- | --- | --- | --- |
| Apple | the apple sprite's width | 60 | 0.42 × the apple sprite's height |
| Critter | 2 × critter radius (28) | 70 | 0.8 × critter radius |
| Fox | 2 × fox radius (40) | 80 | 0.8 × fox radius |

`render` calls `draw_shadows(frame, positions, shadow)` for each kind just before that kind's sprites: apples, then critters (living only), then foxes. So a critter's shadow can fall on an apple, but never on another critter (spec "Shadows do not cover sprites of their kind"). `draw_apples`, `draw_critters` and `draw_foxes` keep their signatures and return values; `draw_shadows` returns its rectangles, which the "same farm for every seed" test adds to the apple rectangles.

Alternative: bake each shadow into its sprite. Rejected: the shadows of one kind would then cover the sprites of that kind drawn before them.

### 7. HUD pill

`draw_hud` keeps its signature and the text. The box becomes a pill: text (250, 248, 240) on (28, 32, 24) at alpha 185, padding 14 × 7, corner radius half its height, its top 4 pixels from the frame's. It covers the middle of the top fence, as in n6. `HUD_TOP`'s comment ("hides no corner opening") and `RING_COLOR`'s ("stands out on the pale ground") are updated.

### 8. The removed `decoration_density`

`RenderConfig` keeps `decoration_seed` (it now seeds the lawn and the dirt; renaming it would break every saved run) and `hud_font_size`. `FarmConfig.from_dict` removes `decoration_density` from a `render` section before checking keys, next to the existing exception for `foxes.new_fox_every_s`. Runs saved from now on no longer write it.

Alternative: keep `decoration_density` and give it a new meaning, such as tufts per tile. Rejected: a parameter whose meaning changed silently is worse than a dropped one, and older runs would draw a different lawn.

### 9. Fox entry parameters

`FoxConfig` gains `entry: str = "gate"`, checked to be `gate` or `corners`, and `entry_gap_s: float = 1.0`, checked to be positive; `FarmConfig.entry_gap_ticks` is max(1, round(gap × ticks per second)), 30 by default. `from_dict` gives a `foxes` section without `entry` the value `corners`, beside the `new_fox_every_s` exception; `entry_gap_s` takes its default, which corners never use. `FarmLayout.from_config(world, entry)` marks the openings: with `gate`, the 3 tiles of the bottom row centered in it (columns (cols − 3) // 2 to + 2, so 20 to 22) are one opening with center (1075, 1175); with `corners`, the four corner tiles, as today. `World` passes `config.foxes.entry`. The gate is always 3 tiles wide, a layout constant: the gate image is drawn for exactly that width.

Alternative: put the entry in the `world` section, since the layout reads it. Rejected: PRD §4.4 lists the entry among the fox parameters, and `--set foxes.entry=corners` sits next to the other fox levers used in tuning.

Alternative: no compatibility, the gate only. Rejected: the runs in `runs/`, the S6 tuning runs among them, would replay and evaluate differently from what they trained and what the S6 log records.

### 10. Fox arrivals (`sim/foxes.py`)

`arrival_ticks(config, start, stop)` lists, in order, every tick in [start, stop) at whose end a fox arrives, with the opening it takes. With `gate`: the first foxes at G + i × E for i < count (90, 120, 150, 180 by default), then the new foxes at G + k × N for k ≥ 1 (690, 1290, ...), with G the last grace tick, E the entry gap and N the new-fox interval in ticks. With `corners`: only the new foxes, since the first ones stand in the corners from tick 0. A tick that is both (only with unusual parameters) brings both foxes. A world with zero foxes has no arrivals.

`Foxes` starts with no fox on the field with `gate`, and as today with `corners`. `hunt(tick, ...)` runs the walk in, chase, push and catch only after the grace period, as today, then, at every tick, appends the foxes that `arrival_ticks` lists for it, through `arrive()`, which already takes the next opening in turn (always the gate when there is one opening) and faces the fox along its walk in. So the first fox stands in the gate at the end of tick 90, the last tick of the grace period, and walks in from tick 91. `arrival_ticks` is the one place that knows the schedule: the gate's animation reads it too (decision 11).

Alternative: keep every fox in the arrays from tick 0 with an `arrived` flag. Rejected: every reader of `Foxes.pos` (senses, push, catch, drawing, sensed targets) would need the mask, while the new-fox path already grows the arrays.

### 11. The gate's animation (`render/gate.py`, `frame.py`)

**Openness.** `gate_openness(tick, arrivals)` is 1 inside any window [a − 12, a + 20] around an arrival tick a at the gate; outside, it falls linearly to 0 over 12 ticks from the nearest window. So the gate starts opening 24 ticks (0.8 s) before a fox appears, is fully open when it arrives, stays open while it walks in (10 ticks) and 10 ticks more, and is shut 32 ticks after it arrived. The first four foxes' windows overlap, so the gate starts opening after tick 66, stays open from 78 to 200, and is shut at 212; for the fifth fox, 666 to 722. The renderer asks `arrival_ticks(config, tick − 32, tick + 25)` for the arrivals that matter, so the state needs no history: the window, a snapshot and a video show the same gate at the same tick, also after a restart or a jump. With `corners`, on the empty farm or with no foxes, there is no arrival at the gate, and the gate stays shut.

**Drawing.** The gate image is split at the hinges and the seam (decision 2): the posts and rail stubs go into the background; the two leaves are drawn each frame, right after the background is copied and before the apples' shadows. At openness p, each leaf is scaled horizontally to 1 − 0.82 p of its width, keeping its hinge edge in place, and darkened by 1 − 0.3 p, as a leaf swinging toward the viewer narrows and leaves the light. `FrameRenderer` builds the leaves once for 13 values of p (0, 1/12, ..., 1), with the vignette factor applied, and draws the nearest one: with 12-tick ramps, one step per tick. The hinges are 91 pixels apart; at p = 1 each leaf is 8 pixels wide, so the opening between them is about 75 pixels, wide enough for a 40-pixel fox.

Alternative: a second, open-gate image from the user. Rejected for now: switching between two images pops, while the narrowing leaves animate, and the prototype at real size reads as a swinging gate. An open-gate image could replace the end state later with no change to the specs.

Alternative: openness from the foxes' distance to the gate. Rejected: a fox chasing near the bottom fence would open it, and the gate would not open before a fox appears in it.

### 12. Tests pinned to the corners

The fox, sense, layout and render tests that place or count foxes at the corners keep their meaning by setting `foxes.entry` to `corners`; the default-configuration scenarios move to the gate. Every test that only needs foxes somewhere on the field (chasing, catching, resting, pushing, the turn limit in a whole round) keeps the default and, where it reads foxes at tick 0, steps past tick 180 first.

### 13. Training the reference run again

The gate changes every round, so `reference/` is trained again, as the spec `reference-run` requires when a change breaks it. The procedure follows S6:

1. **Baseline.** With the new defaults and no `--set`, train 300 generations with run seeds 0 and 1, in parallel (`farm train --generations 300 --name s7a-gate-seed<S> --seed <S>`), and evaluate each (`farm eval`, generations 0 and last, 10 seeds). Accept when both meet ×3 for every species, aiming for ×3.3 on the weakest, so the reference run is not a lucky seed.
2. **Tuning, only if the baseline misses.** Screen candidates at 100 generations, run seed 0, with `--set`, into `runs/tuning/s7a-*`, up to 6 at a time with single-threaded numpy, each evaluated. Levers, in this order, all fox parameters: `foxes.entry_gap_s`, `foxes.new_fox_every_s`, `foxes.speed`, `foxes.count`, `foxes.grace_s`. Critter, apple, brain and evolution parameters stay as S6 left them. Confirm the best candidate at 300 generations on seeds 0 and 1, with the same acceptance as the baseline. Every experiment gets a row in the log below.
3. **Stop rule.** If no candidate meets ×3 for every species, or is clearly heading there, after the five levers, stop and consult the user before changing anything else.
4. **Reference.** Set accepted values as the defaults, train `reference` with a confirmation seed that passed, evaluate it with `--out` into its directory, and copy `config.json`, `metrics.csv`, `best.npz`, `eval.csv` and `levels/` into `reference/`. Update the numbers in `README.md`, PRD §11 and §13.

**Tuning log.** Same columns as the S6 log: improvement is the last generation's mean lifetime divided by generation 0's, on the 10 evaluation seeds.

| # | Change from the defaults | Gens | Seed | Bird | Rabbit | Mouse | Time per round (s) | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | none (gate, baseline) | 300 | 0 | ×3.90 (21.1 → 82.3) | ×3.40 (21.9 → 74.4) | ×3.57 (28.5 → 101.7) | 2.43 | Met, ×3.40 on the weakest, the rabbit. Generation 299: 10.4 of 120 critters alive at the end, rounds of 179 s on average. Trained beside #2: 12.2 min |
| 2 | none (gate, baseline) | 300 | 1 | ×3.73 (19.0 → 70.9) | ×4.17 (23.2 → 96.8) | ×3.45 (24.7 → 85.3) | 2.45 | Met, ×3.45 on the weakest, the mouse. Both seeds meet ×3 with the ×3.3 margin, so no fox parameter is tuned (steps 2 and 3 skipped) |

The reference run is #1 trained again under its own name: `farm train --generations 300 --name reference` (run seed 0), alone on the machine, in 11.3 min (2.25 s per round). Its `best.npz`, `metrics.csv`, levels (generations 0, 12, 40, 94 and 299) and `eval.csv` are byte-identical to #1's. One round of its generation 299 takes 2.7 s.

## Risks / Trade-offs

- [The gate makes S1 harder to meet: the bird passed S6 with ×3.03 to ×3.33] → Decision 13: baseline on two seeds, then fox-only tuning with a log and a stop rule. The retraining comes right after the simulation work (tasks), before the visual work, so a problem shows early.
- [All danger now comes from one point, so critters may learn to stay away from the bottom middle, which could make rounds easier or the behavior less varied] → Criterion S2 is checked again on the new reference (task 7.2). If the critters only hide, fox parameters such as `new_fox_every_s` are the levers to try first.
- [A fox can arrive while another stands at the gate's entry point, and foxes push each other apart only once inside] → The first foxes are 30 ticks apart and need 10 to walk in, so they never overlap in the gate. A new fox can overlap a chasing fox for a few ticks; accepted.
- [Older runs depend on the `from_dict` exception] → A test loads a configuration saved before this change and replays a generation of it unchanged.
- [The fence, gate and tuft crops are tied to pixel boxes in these exact files] → They live as named constants next to `REQUIRED_FILES`, with a comment naming the file each belongs to. A test checks the loaded sizes (fence 44 tall, gate 56 tall, tufts 17 and 21 wide), so swapping the art fails loudly.
- [Building the background takes about 0.25 s per `FrameRenderer`, also in tests that build one] → The window and snapshot pay it once. The test fixtures that build a renderer are module-scoped already. Each subprocess test that renders a frame (`farm watch`, `farm snapshot`) adds about 0.25 s.
- [FFT results could differ across numpy builds or CPUs, so two machines might draw a slightly different lawn] → The spec only requires the same farm for every round seed on one machine. Snapshot tests compare frames made in the same environment.
- [Green gauges and the green lawn have less contrast than on the pale sketch ground] → The gauge keeps its dark translucent background (20, 20, 20, 150), so the bar reads as a dark slot with a colored fill. Checked on the reference snapshots (task 6.2).
- [The HUD now covers part of the top fence] → Accepted, as in n6.

## Migration Plan

Runs saved before this change load with `foxes.entry` set to `corners` and without `decoration_density`, and play as they were trained (decisions 8 and 9). `reference/` is replaced by the retrained run (decision 13). Rolling back is reverting the change's commit, which restores the sketch tiles and the previous `reference/` from git.
