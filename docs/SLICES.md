# Slices — Farm: Neuroevolution POC

Delivery order for [PRD.md](PRD.md). Each slice is a thin vertical cut: it ends with something you can run and see. Each slice becomes one OpenSpec change, proposed with `/openspec-propose` and named as in the table.

| # | Slice | OpenSpec change | Demo in one line |
| --- | --- | --- | --- |
| S1 | The farm | `s1-farm-field` | A window shows the fenced farm, with apples appearing on the grass |
| S2 | Critters with random brains | `s2-critter-brains` | 120 random critters of 3 species wander, bump, eat and starve |
| S3 | Foxes and the round | `s3-foxes-round` | A full generation-0 round: foxes break in, round ends on its own |
| S4 | Evolution loop | `s4-evolution-loop` | `farm train` prints fitness climbing for each species |
| S5 | Watch any generation | `s5-watch-generation` | Replay generation 0, then generation 50, and see the difference |
| S6 | Balance and benchmark | `s6-balance-benchmark` | `farm eval` shows every species living 3× longer |
| S7 | Brain view | `s7-brain-view` | A side panel shows the highlighted critter's network firing |
| S7a | Farm art and the gate | `s7a-farm-art` | The gate opens and the foxes come in one at a time, on a cartoon farm |
| S8 | Videos and charts | `s8-videos-charts` | 1920 × 1080 `.mp4` files for milestone generations, and charts |
| S9 | Presentation | `s9-presentation` | The reveal.js deck opens in a browser and plays the videos |

S1–S5 form the minimum loop: simulate, evolve, watch. S6 makes the result convincing. S7, S7a, S8 and S9 produce the presentation material.

---

## S1 — The farm

**Goal:** Set up the project, draw the farm, and prove the split between the headless simulation and the renderer.

**Delivers**
- `uv` project pinned to Python 3.12, with `numpy`, `pygame-ce`, `pytest`, `ruff`.
- `src/farm/` package and a `farm` command-line entry point with subcommands.
- Config with defaults loaded from one place (PRD §4).
- Asset loading from `assets/`; `Glossy Red Apple Icon.png` renamed to `apple.png`.
- Tile map: grass, decoration layer from a fixed seed, stone courtyard in the center, fence with rotated corners and the four corner gaps (PRD §8.1).
- World state as numpy arrays; apple spawning (initial count, rate, cap), seeded, inside the fence.
- Window that scales the 2150 × 1200 frame to fit the screen, with `--scale`; minimal HUD (tick, apples).
- `farm watch --empty` opens the window and runs the world.

**Done when**
- `uv run farm watch --empty` shows the fenced farm and apples appearing up to the cap, in a window that fits the screen.
- `uv run pytest` passes: spawn rate, cap, apples only inside the fence, identical apple positions for the same seed.
- The simulation package imports no pygame (a test checks this).

**Depends on:** nothing.

---

## S2 — Critters with random brains

**Goal:** Critters of three species that sense, think and move, driven by randomly initialized networks.

**Delivers**
- Species config (PRD §4.3): speed, energy per apple, maximum reserve, sprite.
- Critter state: species, position, heading, energy, alive flag, apples eaten, tick and cause of death.
- Spawn in the central courtyard, species mixed.
- The 16 egocentric sensors (PRD §5.1). Fox sensors read "nothing" until S3 adds foxes.
- Brain module, independent of the farm: genome ↔ weight matrices, batched forward pass for all critters in one call.
- Movement from turn and throttle outputs, clamped inside the fence.
- Soft collision between critters.
- Eating (not when full, never above the species maximum), energy drain, starvation.
- Renderer: species sprites and the energy gauge above each critter (toggle `g`); HUD shows critters alive per species.

**Done when**
- `uv run farm watch --random` shows 120 critters of 3 species moving in varied, random ways, bumping instead of overlapping; some eat, most starve.
- Tests cover: sensor values for hand-placed scenes (apple straight ahead, to the left, behind; nearest neighbor), forward-pass shapes, genome round-trip (flatten → matrices → flatten), eating, full critters do not eat, energy never exceeds the maximum, starvation, overlapping critters are pushed apart.

**Depends on:** S1.

---

## S3 — Foxes and the round

**Goal:** A complete round of the game, with the end condition.

**Delivers**
- Foxes: wait outside the corners, enter through the gaps after the grace period, chase the nearest living critter, catch one critter per touch, cooldown after a catch, push each other apart.
- Fox sensors (nearest and second-nearest fox) wired in.
- Round lifecycle: tick order from PRD §4.5; ends when every species has 2 or fewer alive, or at the tick cap.
- Per-critter round results: ticks alive, apples eaten, cause of death.
- Renderer draws foxes; HUD shows deaths by cause.

**Done when**
- `uv run farm watch --random` plays a full generation-0 round that ends on its own.
- Tests cover: foxes stay out during the grace period, a fox catches a critter it touches, cooldown blocks a second catch, foxes do not overlap, the end condition per species, the tick cap, the same seed gives the same results.

**Depends on:** S2.

---

## S4 — Evolution loop

**Goal:** The evolution loop (PRD §3, Terms): headless training across generations, one genetic algorithm per species, with saved results.

**Delivers**
- Environment interface (PRD §10): the farm runs a round and returns per-critter fitness; the genetic algorithm does not import the farm.
- Fitness = ticks alive, averaged over the rounds of the generation (rounds per generation configurable, default 1).
- The genetic algorithm, run once per species per generation: rank, elitism, top-K parent pool, uniform crossover, Gaussian mutation (PRD §6.2).
- `farm train --generations N --name <run>`: per-round seeds, one stats line per species per generation.
- Run directory: `config.json`, `metrics.csv`, `generations/gen_XXXX.npz`, `best.npz` (PRD §7).
- A timing measurement of one round.

**Done when**
- `uv run farm train --generations 50` finishes and the mean fitness of each species trends upward.
- One round runs in 3 s or less (if not, profile and vectorize before moving on).
- Tests cover: elites are copied unchanged, children only contain genes from two parents of the same species before mutation, the mutation rate holds statistically, the same run seed gives the same metrics.

**Depends on:** S3.

---

## S5 — Watch any generation

**Goal:** See what a saved generation learned.

**Delivers**
- `farm watch --run <dir> --gen <n>`, `--level <name>` and `--best`; `farm snapshot` takes the same options.
- Five skill levels per run (`dumb`, `medium`, `ok`, `good`, `best`), chosen by learning progress and saved in the run's `levels/`; `farm train` writes them and `farm levels` rewrites them or picks them by hand.
- `--best` plays the best mix: 8 critters of each level per species, with the `best` elites.
- Replay uses the saved round seed by default, or `--seed` to try another.
- HUD shows the generation number and level.
- A gold star over each elite's head.
- Highlighted critter (top elite of a species, a key cycles the species) with sensor lines to its nearest apple, foxes, fence point and neighbor.
- Keyboard: space to pause, `+`/`-` to change speed, `r` to restart the round.

**Done when**
- Replaying generation 0 and the last generation of an S4 run shows an obvious difference in behavior.
- Replaying a generation with its saved seed reproduces the training results (same deaths at the same ticks); a test checks this headless.

**Depends on:** S4.

---

## S6 — Balance and benchmark

**Goal:** Tune the parameters until learning is clear and measurable for every species, then produce the reference run.

**Delivers**
- `farm eval --run <dir> [--gens 0,last] [--seeds 10] [--out eval.csv]`: mean lifetime, apples eaten, deaths by cause and round length, per species and generation, on 10 fixed evaluation seeds, with the improvement and a criterion S1 line.
- `farm train --set PARAM=VALUE` changes any configuration parameter for one run, so experiments need no code change.
- A generation kept only as a level file can still be watched and evaluated by its number.
- Tuned defaults committed to config: a 180 s tick cap, an apple every tick up to 200, foxes at 4.5 px/tick, and a bird with 6 s per apple and a 15 s reserve. The change's design keeps the log of every experiment.
- Decisions on the PRD's open questions: fixed difficulty, no fox turn limit, 1 round per generation.
- The reference run in `reference/`: 300 generations trained with the defaults, with its `config.json`, `metrics.csv`, `best.npz`, `levels/` and `eval.csv`. Tests check that it still matches the code.

**Done when**
- The reference run meets PRD success criterion S1 for every species (final mean lifetime ≥ 3× generation 0, on 10 seeds).
- Watching the final generation meets criterion S2 (critters visibly forage and flee).

**Depends on:** S5.

---

## S7 — Brain view

**Goal:** Make the network visible while it works, for the presentation.

**Delivers**
- A brain view of the highlighted critter's 16 → 16 → 2 network: in a side panel of the watch window when the screen has room, as a semi-transparent overlay in a corner otherwise (the overlay is what videos use).
- Node color shows activation; edge color and thickness show weight sign and magnitude.
- Input and output labels (apple, fox 1, fox 2, fence, neighbor, energy; turn, throttle).
- Toggle with a key and a `--brain` flag.

**Done when**
- Watching the reference run with `--brain` shows inputs and outputs changing as the critter approaches an apple or a fox.

**Depends on:** S5. Can run in parallel with S6.

---

## S7a — Farm art and the gate

**Goal:** Make the farm look like a cartoon farm before the videos are recorded, and let the foxes come in through a gate.

**Delivers**
- New art in `assets/`: grass, dirt, a wooden fence and a gate. The gray sketch tiles are removed.
- A lawn painted from smooth noise in the grass art's colors, with tufts cut from it: no tile grid shows. The courtyard becomes one dirt patch with rounded corners. A gentle vignette darkens the edges.
- A wooden fence along the border, closed at the corners, and a gate in the middle of the bottom fence.
- Foxes come in through the gate: none on the field during the grace period, then one at a time, 1 s apart, and each new fox every 20 s through the gate too. The gate opens just before each fox arrives and closes after it, animated from the one gate image.
- `foxes.entry` (`gate`, the default, or `corners`) and `foxes.entry_gap_s`. Runs saved before S7a load with `corners` and play as they were trained.
- Soft shadows under apples, critters and foxes, and a rounded HUD.
- `render.decoration_density` removed; older runs that hold it still load.
- The reference run trained again with the gate, and evaluated.

**Done when**
- The reference run, trained again with the gate, meets criterion S1 for every species.
- Watching it shows the farm as in the chosen prototype (`out/visual/n6.png`), with the gate opening for each fox.
- `uv run pytest` passes.

**Depends on:** S7.

---

## S8 — Videos and charts

**Goal:** Produce the media files for the slides.

**Delivers**
- `farm record --run <dir> --gen <n> --out <file.mp4>`: off-screen render piped to ffmpeg; H.264, 30 fps, 1920 × 1080 (the field scaled to the full width, brain view as an overlay in a corner); playable in a browser.
- `farm record --run <dir> --milestones 0,10,50,last`: one video per milestone, plus an optional 2 × 2 grid video with generation labels.
- `farm plot --run <dir>`: charts per species for fitness (best/mean/median), deaths by cause, and apples eaten per generation, saved as SVG and PNG.
- Output goes to `presentation/assets/`: the charts to `charts/`, committed; the videos to `videos/`, git-ignored (`*.mp4`) and rebuilt by `farm record --run reference --milestones --grid`.

**Done when**
- The milestone videos and charts for the reference run exist and play or open correctly.
- A recorded video matches the watched replay of the same generation and seed.

**Depends on:** S6 (reference run), S7 (brain view overlay) and S7a (the farm art, the gate and the reference run trained with it).

---

## S9 — Presentation

**Goal:** The reveal.js deck that tells the story, for a technical audience.

**Delivers**
- `presentation/index.html`: 14 slides following the outline in PRD §9, for a talk of about 11 minutes, with a speaker note on each. reveal.js 6.0.2 is vendored in `presentation/vendor/`, so the deck opens from the file system, offline.
- A navigation bar under the slides (Previous, a slide picker, the position, Next), the keyboard, full screen and the speaker view. A video plays when its slide opens and stops when it closes; a missing video names its file and the command that records it.
- `farm diagrams --run <dir>`: SVG diagrams of the network, the genome as matrices and as a gene vector, crossover and mutation, drawn from the run's two best genomes, and of tanh beside the sigmoid and ReLU, into `presentation/assets/diagrams/` and committed. The RL loop and the generation loop are HTML and inline SVG in the deck.
- `presentation/assets/farm.png`: a frame of the farm, from `farm snapshot --run reference --best --ticks 600`.
- Code slides with the real forward-pass (`layers`) and generation-step (`next_generation`) code from the repo.
- Videos and charts from S8, inline. The videos are not in git: from a fresh clone, run `uv run farm record --run reference --milestones --grid` (3 to 4 minutes) before opening the deck.
- `tests/test_deck.py`: the deck loads nothing from the network, every marked number equals the reference run's, an unmarked digit fails, and every code snippet is the repository's code.

**Done when**
- Opening `presentation/index.html` in a browser, offline, shows every slide with working videos.
- Every number on the slides (genome size, generations, improvement factor per species) matches the reference run.

**Depends on:** S8.
