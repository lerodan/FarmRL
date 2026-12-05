# Proposal

## Why

S8 records the videos the presentation is built on, so the farm should look its best before then. Today it is drawn with a gray sketch tileset: a white grid of grass tiles, gray plant doodles, a stone courtyard and a thin wall. The critters and foxes are bright cartoon sprites that do not match it, and the tile grid shows on every frame. New cartoon art is now available (`assets/new-assets/`: grass, dirt, a wooden fence and a gate), and a series of prototypes ended in one look the user picked (`out/visual/n6.png`, git-ignored).

With a real gate on the farm, the user also wants the foxes to use it. Today four foxes stand in the four corners from the first frame. Instead, the gate opens and the foxes come in one at a time, which reads at a glance in a video and gives the critters one clear direction of danger. Slice S7a, added to `docs/SLICES.md` between S7 and S8, brings both in.

## What Changes

- **Lawn.** The ground is one continuous lawn in the colors of the new grass: large soft patches in two shades, grass tufts cut from the new grass art, and small darker ovals. It is painted from smooth noise, so no tile grid shows and nothing repeats. The gray decoration layer (`floor_plants.png`, `plants.png`) goes away.
- **Dirt courtyard.** The 11 × 8 courtyard where critters spawn becomes a single dirt patch with rounded corners and a thin darker rim, in the colors of the new dirt art, with soft patches, dots and a few pebbles.
- **Wooden fence, closed at the corners.** The border is drawn with the new fence segments (posts and two rails), with each pair of neighboring segments sharing a post and one post at each corner. The side fences are turned 90° with their posts facing out.
- **Foxes come in through the gate.** The four corner openings close, and the three middle tiles of the bottom fence become the only opening, with a wooden gate in it. During the 3-second grace period no fox is on the field. Then the foxes come in one at a time, 1 second apart: each appears in the gate, walks straight in, and starts chasing. The new foxes that arrive every 20 seconds come in the same way. A fox that has not come in yet is neither drawn nor sensed.
- **The gate opens.** The gate opens just before each fox arrives, stays open while it comes in, and closes after it. It is animated from the one gate image: each leaf narrows toward its hinge, as a door seen from the front does when it swings. No new art is needed.
- **Older runs keep their corners.** A new parameter, `foxes.entry` (`gate` by default, or `corners`), says where the foxes come in, and `foxes.entry_gap_s` (1 s) spaces the first foxes at the gate. A saved run without `foxes.entry` was trained with the corners and loads with `corners`, so it replays and evaluates exactly as it was trained. With `corners`, the farm keeps its corner gaps and the gate stays closed.
- **The reference run is trained again.** With the gate, `reference/` no longer matches the code. It is trained again with the defaults, evaluated, and must meet criterion S1 again. If a species misses ×3, only the fox parameters are tuned, as in S6, with every experiment logged in the design. If the fox parameters cannot fix it, the user is consulted.
- **Finish.** A gentle vignette darkens the field toward its edges. Each apple, critter and fox casts a soft shadow just below it. The HUD becomes a rounded, darker pill.
- **Same farm every time.** Everything in the background is still drawn from `render.decoration_seed` alone. The gate's state depends only on the tick and on when the foxes arrive, so every round, snapshot and video shows the same farm.
- **Assets.** The new fence, gate and grass art are moved into `assets/`, along with the dirt art the courtyard colors come from. The sketch tiles that are no longer drawn (`grass.png`, `floor_plants.png`, `plants.png`, `tiles_center.png`, `floor_wall_damaged.png`, `floor_wall_edge.png`) are removed.
- **Configuration.** `render.decoration_density` is removed, as the decoration layer it sized is gone. Saved runs that still have it load as before, and the parameter is ignored.
- **Docs.** `docs/SLICES.md` gains slice S7a, and S8 depends on it. The PRD describes the gate and the new fox entry (§1, §4.1, §4.4, §4.5, §12), the dirt courtyard (§4.3), the new assets (§8.1), the reference run's new result (§11), and the decision itself, next to the S6 decisions (§13). The README follows.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `farm-layout`: the gate, three tiles in the middle of the bottom fence, becomes the opening by default, and the corners become fence. With `foxes.entry` set to `corners`, the four corner openings stay as before.
- `foxes`: `foxes.entry` and `foxes.entry_gap_s`. With the gate, no fox is on the field during the grace period, the first foxes come in one at a time, and new foxes come in through the gate. Older runs load with `corners`.
- `critter-senses`: a fox not yet on the field reads as absent, and every opening counts as fence.
- `farm-viewer`: the new background (lawn, dirt courtyard, wooden fence, gate, vignette), the gate opening for each fox, the shadows, and foxes drawn only once they arrive.
- `training-runs`: a run saved with the removed `render.decoration_density` parameter still loads, and its configuration equals the same configuration without it.

## Impact

- Simulation code: `config.py` (`foxes.entry`, `foxes.entry_gap_s`, older runs load with `corners`; `RenderConfig` loses `decoration_density`), `sim/layout.py` (the openings depend on the entry), `sim/foxes.py` (foxes arrive one at a time through the gate), `sim/world.py` (the layout gets the entry).
- Rendering code: `render/background.py` (lawn, dirt courtyard, fence, the gate's posts, vignette), a new `render/ground.py` (lawn and dirt textures), a new `render/gate.py` (when the gate is open, and its leaves), `render/assets.py` (new files, cropping the fence, gate and tufts from the art), `render/frame.py` (the gate's leaves, shadows, HUD pill).
- Tests: the layout, fox, sense and render tests that assume the corners are updated or pinned to `corners`. New tests cover the gate entry, older runs, the gate's animation, the background, the shadows and loading the old parameter.
- `reference/` is trained again: new `config.json`, `metrics.csv`, `best.npz`, `levels/` and `eval.csv`. Two 300-generation trainings take about 13 minutes each, plus tuning runs if S1 is missed.
- Assets: four new art files in `assets/`, six sketch tiles removed. The untracked `assets/new-assets/` folder is emptied into `assets/`.
- Building the background takes about 0.25 s, once per window, snapshot or video. Drawing a frame stays near 1.3 ms.
- No new dependencies.
