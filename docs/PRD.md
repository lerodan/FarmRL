# PRD — Farm: Neuroevolution POC

## 1. Summary

A small fenced farm where three species of **critters** (birds, rabbits and mice) must eat apples that appear on the grass while avoiding **foxes** that come in through a gate in the fence. Each critter is controlled by its own small neural network. Nobody trains the networks with gradients, and nobody tells the critters what to do. Each species runs its own **genetic algorithm**: the critters that survive longest breed the next generation of their species. After a few hundred generations, each species has evolved its own survival strategy.

The POC exists to **teach how reinforcement learning works**, through a technical presentation with videos of the critters at different stages of evolution. The game does not need to be playable.

## 2. Goals and non-goals

### Goals

- G1: A headless, deterministic simulation fast enough to train hundreds of generations in minutes on a laptop.
- G2: Visible learning: critters at generation 0 behave randomly; critters at the final generation forage and avoid foxes.
- G3: Different species with different bodies evolve different strategies, using the same brain architecture.
- G4: A replay and recording tool that renders any saved generation to a window or to an `.mp4` video.
- G5: A reveal.js presentation, for a technical audience, that explains the network and the genetic algorithm and shows the evolution through videos and charts.
- G6: The best weights of each species are saved at the end of a run and can be loaded and watched later.
- G7: The brain and the genetic algorithm know nothing about the farm, so another game could reuse them.

### Non-goals

- A playable game (no player input, no sound, no menus).
- Gradient-based RL (Q-learning, PPO). It is mentioned in the presentation for contrast only.
- Evolving network topology (NEAT). The topology is fixed; only weights evolve.
- Interbreeding between species, or population sizes that change between generations.
- Learning foxes. Foxes use a fixed scripted AI.
- GPU, multiprocessing, or distributed training.

## 3. Design principle: no instructions

Reinforcement learning (RL) frames a problem as an **agent** acting in an **environment**, choosing **actions** from **observations** to maximize a **reward**. The mapping from observation to action is the **policy**. Classic RL methods (Q-learning, policy gradients, PPO) improve the policy by gradient descent. **Neuroevolution** solves the same problem without gradients: it treats the policy's weights as a genome, keeps the genomes that scored best, and breeds new ones by crossover and mutation.

This POC never tells a critter what to do. Two choices remain ours, and the presentation must state them:

1. **What a critter can sense.** Senses limit which strategies can evolve. For example, a critter can only learn "I am about to starve, so I will risk running past a fox to reach an apple" because it can sense its own energy.
2. **What counts as success.** Fitness is **survival time only**. There is no bonus for eating: critters eat because the ones that did not eat died.

Everything else (when to eat, when to flee, whether to stay with the group) is left to selection.

### Terms

These names mean the same thing in the docs, the code and the presentation.

| Term | Meaning |
| --- | --- |
| Environment | The farm as the evolution loop sees it: given genomes and a round seed, it plays one round and returns the fitness of each critter. Another game would be another environment. |
| Round | One game on the farm, from spawn to the end condition (§4.5). |
| Genome | One critter's brain weights as a flat array of numbers (§5.2). The genetic algorithm sees only genomes. |
| Generation | One population of genomes per species, evaluated over one or more rounds. |
| Fitness | A critter's score: ticks alive, averaged over the rounds of its generation (§6.1). |
| Genetic algorithm | The generation step (§6.2): from one species' genomes and their fitness, it breeds that species' next generation. It knows nothing about the farm. |
| Evolution loop | The loop that ties them together, once per generation: play the rounds in the environment, hand the fitness to the genetic algorithm, print the stats and save the generation. `farm train` runs it. |
| Training | Running the evolution loop. No gradients are involved: here, training means evolving. |
| Run | One execution of `farm train`, with its seed, its configuration and its saved generations (§7). |
| Neuroevolution | The whole approach: evolving the weights of neural networks with a genetic algorithm. |

## 4. Simulation

All values in this section are defaults in a config file. Slice S6 tuned them so that every species learns (criterion S1 in §11); `--set` changes any of them for one run (§7).

### 4.1 World

- 2150 × 1200 units, close to 16:9 so the farm fills a slide; one unit is one pixel at full resolution. The world diagonal is about 2460.
- Laid out as a grid of 50 px tiles (43 × 24): the fence, the gate and the courtyard follow tile boundaries. The ground is drawn without a visible grid (§8.1).
- A fence one tile thick runs around the border, so the area inside the fence is 2050 × 1100. Critters are clamped inside it.
- A gate in the middle of the bottom fence, three tiles wide, is where foxes come in. The fence is closed at the corners. Runs trained before the gate (S7a) keep a gap at each of the four corners instead (§4.4).
- Fixed time step: 30 ticks per simulated second. Videos play at 30 fps, so one tick is one frame.
- The simulation core is pure numpy and does not import pygame.
- Every round is fully determined by a seed. The same genomes plus the same seed replay the identical round.

### 4.2 Apples (food)

| Parameter | Default |
| --- | --- |
| Apples at round start | 70, at uniform random positions inside the fence |
| Spawn rate | 1 apple every tick |
| Maximum apples on the field | 200 |

- A critter eats an apple by touching it. The apple disappears and the critter gains its species' energy per apple.
- **A critter with a full energy reserve does not eat**: the apple stays on the field for someone else.

### 4.3 Critters and species

Energy is measured in **seconds of life left**. It drops by one second per second. A critter starts each round with a full reserve, and eating can never take it above its species' maximum. This keeps fast species from stockpiling energy just because they reach apples first.

| Species | Sprite | Speed (px/tick) | Energy per apple (s) | Maximum reserve (s) |
| --- | --- | --- | --- | --- |
| Bird | `bird.png` | 8.0 (1.78× fox) | 6 | 15 |
| Rabbit | `rabbit.png` | 6.75 (1.5× fox) | 8 | 20 |
| Mouse | `mouse.png` | 6.25 (1.39× fox) | 15 | 35 |

Shared by all species:

| Parameter | Default |
| --- | --- |
| Critters per species | 40 (120 in total) |
| Body radius | 14 px |
| Maximum turn rate | 0.2 rad/tick |

- Each critter has a species, position, heading, energy and brain.
- All critters spawn inside a central courtyard (a dirt patch), at random positions and headings. Species are mixed.
- **Soft collision**: critters cannot overlap. Overlapping bodies push each other apart, across all species. Without this, critters of the same species, with near-identical brains, would end up stacked on top of each other and moving as a single body.
- A critter dies when its energy reaches 0 (**starved**) or when a fox touches it (**caught**). The cause and tick of death are recorded.

Apples are plentiful: the field can make more energy than 120 critters burn. A critter that does not look for food still starves, so finding apples is the first skill to evolve, and reaching them without meeting a fox the second. S6 found food the strongest lever for learning: with the first supply (one apple every 4 ticks, at most 110), more than half of the birds still starved after 100 generations, and the birds' lifetime grew only ×1.3.

### 4.4 Foxes

| Parameter | Default |
| --- | --- |
| Number of foxes | 4 at the start |
| Entry | Through the gate after a 3 s grace period, one at a time, 1 s apart |
| New foxes | One every 20 s after the grace period, through the gate: 12 foxes by 180 s |
| Body radius | 20 px |
| Speed | 4.5 px/tick |
| Cooldown after a catch | 30 ticks (1 s), standing still |

- No fox is on the field during the grace period. Each fox appears in the gate when it arrives, walks straight in to the point just inside it, then chases. The gate opens before each fox and closes after it.
- `foxes.entry` says where the foxes come in: `gate` by default, or `corners`. A run saved before the gate has no `foxes.entry` and loads with `corners`: four foxes wait in the corner gaps from tick 0 and new foxes take the corners in turn, so it replays and evaluates as it was trained.
- Foxes do not eat, do not starve, and have no neural network.
- Fox AI: every tick, move straight toward the nearest living critter, of any species.
- A fox catches one critter per touch.
- Foxes push each other apart (soft collision), so four foxes chasing the same critter do not merge into one.
- Every critter species is faster than the foxes. Foxes win by cornering critters against the fence, by catching critters that go for apples near them, and by outnumbering them.
- New foxes keep coming, so the farm gets more dangerous as the round goes on. Without them, the better the critters learn to escape, the more of them would live to the tick cap.

### 4.5 Round lifecycle

1. Spawn critters (one per genome) in the courtyard and the initial apples. No fox is on the field yet.
2. Each tick: sense, think (batched forward pass), act, resolve collisions, move foxes (after the grace period), resolve catches, bring in the foxes due this tick through the gate (the first four 1 s apart, then one every 20 s), resolve eating, drain energy, resolve starvation, spawn apples.
3. The round ends when **every species has 2 or fewer critters alive**, or when it reaches the **tick cap** (5400 ticks = 180 s).

A generation may play more than one round, each with a different seed, and average the fitness across them. This reduces luck at a proportional cost in training time. Default: 1 round per generation; S6 kept it (§13).

## 5. The critter's brain

### 5.1 Inputs (16)

All sensors are egocentric: angles are measured relative to the critter's heading, so "apple to my left" looks the same anywhere on the map. Each target is encoded as `sin(angle)`, `cos(angle)` and a **proximity** `1 - distance / diagonal`, where the diagonal is the world's (about 2460); it is close to 1 when the target is near.

| # | Input | Meaning |
| --- | --- | --- |
| 1–3 | Nearest apple | Where to eat |
| 4–6 | Nearest fox | Main threat |
| 7–9 | Second-nearest fox | Secondary threat |
| 10–12 | Nearest point on the fence | Avoid being cornered |
| 13–15 | Nearest other critter, any species | Use or avoid the group |
| 16 | Energy / species maximum | How hungry I am |

The "nearest other critter" sensor lets the critters evolve a group strategy if one pays off. Foxes chase the nearest critter, so a critter with others between it and the fox is safer. Biologists call this the **selfish herd** (Hamilton, 1971). It may or may not emerge; the environment allows it but does not require it.

### 5.2 Architecture

A fully connected multilayer perceptron with fixed topology, the same for every species:

```
16 inputs → 16 hidden (tanh) → 2 outputs (tanh)
```

| Layer | Weights | Biases |
| --- | --- | --- |
| Input → hidden | 16 × 16 = 256 | 16 |
| Hidden → output | 16 × 2 = 32 | 2 |
| **Total genome** | | **306 genes** |

The hidden layer size is configurable. 16 keeps the diagram readable on a slide.

### 5.3 Outputs (2)

| # | Output | Mapping |
| --- | --- | --- |
| 1 | Turn | `tanh` in [-1, 1] × max turn rate |
| 2 | Throttle | `(tanh + 1) / 2` in [0, 1] × the species' speed |

### 5.4 Batched evaluation

All 120 brains think in one numpy call, whatever their species. Weights are stacked into arrays of shape `(critters, inputs, hidden)` and `(critters, hidden, outputs)`, and the forward pass is a batched matrix multiply (`np.einsum` or `np.matmul`).

## 6. Evolution (genetic algorithm)

Each species evolves on its own. The steps below run once per species per generation, on that species' 40 genomes only.

### 6.1 Fitness

```
fitness = ticks alive        (averaged over the rounds of the generation)
```

Death order sets the ranking. Critters still alive when the round ends share the maximum; ties are broken at random.

### 6.2 Generation step

| Step | Rule | Default |
| --- | --- | --- |
| Rank | Sort the species by fitness | |
| Elitism | Copy the top E genomes unchanged into the next generation | E = 2 |
| Parent pool | The top K genomes may reproduce | K = 8 (20%) |
| Pairing | Pick two distinct parents from the pool, uniformly at random | |
| Crossover | Uniform: each gene comes from parent A or B with probability 0.5 | |
| Mutation | Each gene, with probability p, gets Gaussian noise N(0, σ) | p = 0.1, σ = 0.2 |
| Refill | Repeat pairing until the species has 40 genomes again | |

The two elites keep the original idea of "the two last survivors are the best": they play the next round unchanged, while the parent pool keeps genetic diversity. Elites must earn their place again every round, so an elite that was only lucky drops out.

### 6.3 Initialization

Generation 0 genomes are drawn from N(0, 0.5). The exact scheme is a design decision in the OpenSpec change that builds the brain.

## 7. Evolution loop (training) and artifacts

- `farm train` runs the evolution loop for N generations headless (no window) and prints one line of stats per species per generation. `--set PARAM=VALUE` (repeatable) changes configuration parameters for one run, such as `--set foxes.speed=4.0` or `--set critters.species.mouse.max_energy_s=20`, so experiments need no code change; `config.json` records the values used.
- Each round uses a seed derived from the run seed, the generation number and the round number.
- Run directory layout (`runs/` is git-ignored):

```
runs/<timestamp>_<name>/
  config.json               # every parameter used, for reproducibility
  metrics.csv               # one row per generation per species
  generations/gen_0000.npz  # genomes per species, fitness, round seeds
  best.npz                  # final elites of each species: "the ideal weights"
  levels/1_dumb.npz ...     # the five skill levels, each a copy of one generation file
```

- `metrics.csv` columns: generation, species, best/mean/median fitness, mean apples eaten, deaths by fox, deaths by starvation, round length in ticks.
- Every generation is saved in full (120 × 306 float32 ≈ 150 KB), so any generation can be replayed later.
- **Skill levels**: five generations kept for watching, from clueless to evolved: `dumb` (generation 0), `medium`, `ok` and `good` (the first generations whose learning progress, the smoothed mean fitness averaged over the species, reaches 25%, 50% and 75% of the run's gain), and `best` (the last generation). Training writes them when it ends; `farm levels` rewrites them or picks them by hand. They let a run be watched after its `generations/` folder (about 45 MB for 300 generations) is deleted.
- **Reference run**: the repository keeps one run of 300 generations, trained with the default configuration, in `reference/`: its `config.json`, `metrics.csv`, `best.npz`, `levels/`, and `eval.csv` from `farm eval`, plus generations 10 and 50 in `generations/`, the milestones of the videos (§8.4) that no level holds (about 1.1 MB; not the other generations). The brain view, the videos, the charts and the presentation (S7 to S9) start from it. Tests check that it still matches the code: when a change alters the defaults or the simulation, the reference run is trained again.

## 8. Visualization

### 8.1 Assets

| File in `assets/` | Use |
| --- | --- |
| `grass.png` | The lawn: painted from smooth noise in the grass art's colors, with grass tufts cut from it, so no tile grid shows and nothing repeats |
| `dirt.png` | The courtyard in the center, where critters spawn: one dirt patch with rounded corners, painted in the dirt art's colors (the file itself is not loaded) |
| `fence.png` | Wooden fence segment with a post at each end: laid along the border with neighbors sharing a post, turned 90° on the sides, closed at the corners |
| `gate.png` | The gate in the middle of the bottom fence. Its posts are drawn with the fence; its two leaves narrow toward their hinges as the gate opens for each fox |
| `bird.png`, `rabbit.png`, `mouse.png` | Critter sprites, one per species |
| `fox.png` | Fox sprite |
| `Glossy Red Apple Icon.png` | Apple (renamed to `apple.png` in S1) |

The lawn's patches and tufts and the courtyard's are placed from a fixed seed (`render.decoration_seed`), so every round and every video shows the same farm; they are decoration only, with no effect on the simulation. A gentle vignette darkens the field toward its edges, and each apple, critter and fox casts a soft shadow.

The animal sprites are 284 px source images. They are scaled down once at load time to the body sizes above: critters are drawn 28 px wide, foxes 40 px. At these sizes the species stay easy to tell apart (yellow bird, dark gray rabbit, light gray mouse with pink ears, orange fox).

### 8.2 Window and video

- The world is always 2150 × 1200. The watch window scales the frame to fit the screen (a 1200 px tall window does not fit most laptop screens); `--scale` overrides the scale. On a screen wide enough, such as an ultrawide monitor, the watch window adds a side panel with the brain view; the HUD stays on top of the field.
- Recorded videos are 1920 × 1080 (16:9, for slides): the field scaled to the full width (1920 × 1072, with thin bars above and below), and the brain view drawn as a semi-transparent overlay in the bottom-right corner, at the video's own resolution (640 × 400) so its labels stay sharp.

### 8.3 What is drawn

- **Energy gauge**: a small semi-transparent bar above each critter, showing energy as a fraction of its species' maximum, colored from green (full) to red (starving). Toggle with `g`.
- **HUD**: generation (and skill level), tick, critters alive per species, apples on the field, deaths by cause, and the playback state (paused, speed).
- **Elite stars**: a small gold star over the head of each elite, the top 2 genomes of each species that the genetic algorithm copies unchanged into the next generation, so the viewer sees how they stand out.
- **Sensor lines**: one highlighted critter (by default the top elite of the first species; `h` cycles the species, then turns the highlight off), with lines to exactly what its sensors read: its nearest apple, both foxes, the nearest fence point and its nearest neighbor. If it dies, the highlight passes to the next-ranked living critter of its species.
- **Brain view**: the highlighted critter's network, with node colors showing live activations (blue toward +1, red toward -1, gray at 0) and line colors the signs of the weights, thicker and more opaque for larger ones; the inputs are labeled by sensor, and turn and throttle show their values. It is in the side panel of the watch window when there is room, and a semi-transparent overlay in the bottom-right corner otherwise, in snapshots and in videos. `--brain` starts the window with it on; `b` shows or hides it.

### 8.4 Commands

- **Watch**: `farm watch --run <dir> --gen <n>` replays one round of that generation in real time, with its saved round seed (the exact round it was scored on) unless `--seed` is given. `--level <name>` replays one of the five skill levels (§7). `--best` plays the best mix: each species fields 8 critters from each level, the `best` level's elites among them, to show how the elites do against every level. `--until-all-dead` plays the same round further, with no tick cap, until every critter is dead. `--brain` starts with the brain view on (§8.3). Keys: space pauses, `+`/`-` change the speed, `r` restarts the round, `h` highlights the next species, `b` shows or hides the brain view, `g` shows or hides the energy gauges.
- **Evaluate**: `farm eval --run <dir> --gens 0,last --seeds 10` plays each listed generation alone on the farm, one round per evaluation seed, and prints per species and generation the mean lifetime, apples eaten and deaths by cause, then each species' improvement from the first listed generation to the last and whether criterion S1 (§11) is met. The evaluation seeds are fixed and the same for every run, and training never plays them. `--out` writes the rows as CSV.
- **Record**: `farm record` renders a round off-screen and pipes frames to ffmpeg to produce an H.264 `.mp4`, one tick per frame at 30 fps, holding the last frame for 3 s. It takes the same rounds as `farm snapshot`. `--highlight SPECIES` picks the highlighted species, whose brain view is on unless `--no-brain` is given. `--milestones` renders one video per listed generation (default: 0, 10, 50, final), named `gen_NNNN.mp4`, into `presentation/assets/videos/`, and `--grid` adds a 2 × 2 grid video comparing four of them side by side: each cell labeled with its generation, without HUD, gauges, highlight or brain view, holding its last frame once its round has ended. Videos are git-ignored (`*.mp4`, about 115 MB for the reference run): recording the same round draws the same frames, so one command rebuilds them.
- **Charts**: `farm plot --run DIR` turns a run's `metrics.csv` into three charts for the slides, each an SVG and a 1920 × 1080 PNG on a dark background, into `presentation/assets/charts/` (`--out-dir` to change it): fitness (best/mean/median seconds alive, one panel per species, under the round cap), deaths by cause (caught, starved or alive at the end, stacked, one panel per species), and apples eaten per critter (one line per species). Each generation's raw value is drawn faint under its 9-generation average, and the milestone generations of the videos (`--milestones`, default 0, 10, 50 and the last) are marked on every panel. Plotting the same run twice writes the same bytes, so the charts are committed.
- **Diagrams**: `farm diagrams --run DIR` draws five SVG diagrams for the slides into `presentation/assets/diagrams/` (`--out-dir` to change it). Four come from the best genomes of a run's last generation (`best.npz`): the first species' best network (one line per weight, colored by sign as in the brain view, §8.3), its genome (the four weight blocks as matrices, then the same 306 genes as one vector), a crossover of the two best genomes, and a mutation of the child. The fifth, `activations`, draws tanh, the brain's activation function, beside the sigmoid and ReLU on one scale. Crossover and mutation run the training's own operators (§6.2) with a fixed seed, so drawing the same run twice writes the same bytes, and the diagrams are committed.

## 9. Presentation

- Format: reveal.js 6.0.2, vendored in `presentation/vendor/`, so `presentation/index.html` opens from the file system with no web server and no network. Videos, charts and diagrams show inline. The charts, the diagrams and a frame of the farm (`assets/farm.png`, from `farm snapshot`) are committed; the videos are not, and `farm record --run reference --milestones --grid` writes them into `presentation/assets/videos/` before the deck is opened. A video slide whose file is missing names the file and shows that command in place of the player.
- Language: English.
- Audience: software engineers. Equations, numpy snippets and diagrams are welcome.
- Length: a talk of about 11 minutes, 14 slides of about 45 seconds, each with a speaker note of at most about 130 words.
- Navigation: a bar under the slides, always visible, with Previous, a picker that lists every slide by number and title, the position (`5 / 14`) and Next. The arrow keys, space and Page Up/Down also move one slide; F makes the page full screen, bar included; S opens the speaker view, with the note, the next slide and a timer. A video plays muted from its start when its slide opens and stops when the slide closes.
- Outline:
  1. Critters that learn to survive: the last generation's video, full slide.
  2. Learning by evolution: the RL loop (agent, environment, observation, action, reward, policy). The reward here is fitness: how it is computed (ticks alive, until the critter starves or is caught, or the round ends), and how evolution uses it.
  3. The farm: a frame of the farm; the rules for apples, energy, foxes and the round's end; the three species against the fox.
  4. No instructions: the 16 senses, and fitness as time alive. "We never told them to eat."
  5. How a neural network works, for newcomers: one neuron that turns toward the apple and away from the fox, with weights, a bias and tanh; layers; learning as finding the weights.
  6. Activation functions, for newcomers: tanh beside the sigmoid and ReLU, and why tanh suits the turn and the throttle.
  7. The brain: the 16 → 16 → 2 network of the best bird, the forward pass written out (one hidden neuron as a weight times each sense, plus a bias, inside tanh; then the outputs from the hidden values), and the batched numpy code.
  8. The genome: the weights as four matrices, and as one vector of 306 genes.
  9. The generation loop: play a round, rank, keep the elites, pick parents, cross over, mutate, once per species, with the code.
  10. Crossover and mutation, on real genes of the two best birds.
  11. Evolution in video: generations 0, 10, 50 and 299 in the 2 × 2 grid.
  12. Fitness over the generations: the fitness chart, full slide.
  13. What each species learned: the mean lifetime in generations 0 and 299 on the evaluation seeds, the factor, and one line on each species' behavior.
  14. Limits and next steps: NEAT, co-evolving the foxes, comparing with PPO, the same brain in another game. Whether a selfish herd emerged (§5.1) is left as an open question: it has not been measured.
- Checks: `tests/test_deck.py` keeps the deck offline, checks every number on a slide or in a note against the reference run, and checks every code snippet against the repository's code.

## 10. Tech stack and constraints

- Python 3.12, pinned with `uv` (the system Python is 3.15, which pygame may not support yet).
- `numpy` for the simulation and the networks; `pygame-ce` for rendering; `matplotlib` for charts; `ffmpeg` (already installed) for video encoding.
- No machine-learning framework (PyTorch, TensorFlow). Neuroevolution uses no gradients, so autograd, optimizers and GPU support would go unused. The brain and the genetic algorithm are plain numpy, so the code reads like the equations on the slides.
- `pytest` for tests, `ruff` for lint and format.
- Package layout: `src/farm/`, with a `farm` command-line entry point.
- The simulation core never imports pygame. Rendering only reads the simulation state.
- The brain and the genetic algorithm never import the farm. The farm is one **environment**: it runs a round, calls the batched forward pass every tick, and returns the fitness of each individual. A different game would be a different environment, with the same brain and genetic algorithm.
- All code, comments and documentation are in English.

## 11. Success criteria

- S1 (learning): on 10 fixed evaluation seeds, the final generation's mean lifetime is at least 3× that of generation 0, **for every species**.
- S2 (visible behavior): in the final-generation video, a viewer can see critters steer toward apples and turn away from approaching foxes.
- S3 (speed): one round runs headless in 3 s or less on an Apple Silicon laptop, so 300 generations of one round take 15 minutes or less.
- S4 (reproducibility): replaying a saved generation with its saved seeds reproduces the training results, tick for tick.
- S5 (deliverables): the repo contains the trained `best.npz`, the charts and the reveal.js presentation, and one command rebuilds the milestone videos, which are git-ignored.

Measured on the reference run (`reference/`, §7), trained in S6 and again in S7a, when the foxes started to come in through the gate:

- S1: met. From generation 0 to generation 299, the mean lifetime grows ×3.90 for the bird (21.1 s to 82.3 s), ×3.40 for the rabbit (21.9 s to 74.4 s) and ×3.57 for the mouse (28.5 s to 101.7 s). Run seed 1 also meets it with the same configuration; its weakest result is ×3.45.
- S2: met. The user watched the reference run's `best` and `dumb` levels and its best mix, and saw the trained critters flee the foxes, unlike those of generation 0. Checked again on the run trained in S7a: in the `best` level the critters eat and flee the foxes coming in through the gate.
- S3: met. Training took 11.3 minutes for 300 generations on an Apple M5 Max, 2.25 s per round on average. One round of generation 299, which runs to the 180 s tick cap, takes 2.7 s.
- S4: met. The `best` level, replayed with its saved round seed, reproduces its saved results (`tests/test_reference.py` checks it). Training again with the same command rebuilds the same run, byte for byte.
- S5: met. `reference/` holds `best.npz`. The charts (S8), the diagrams and the reveal.js deck (S9) are committed in `presentation/`. The milestone videos are git-ignored: `uv run farm record --run reference --milestones --grid` writes generations 0, 10, 50 and 299 and the 2 × 2 grid into `presentation/assets/videos/` in 3 to 4 minutes on an Apple M5 Max, about 115 MB.

## 12. Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| Balance is off: foxes catch everyone, or nobody | All parameters live in config; S6 is a dedicated tuning slice. |
| One species dominates, or another always dies first | Species trade-offs are tuned in S6; each species is ranked only against itself, so a weak species still evolves. |
| Lucky spawns reward bad brains | Central spawn, foxes through the gate after a grace period, top-K parent pool, elites re-tested every round, optional multiple rounds per generation. |
| Rounds never end once critters get good | Tick cap of 5400 (180 s). |
| Critters merge into one body | Soft collision and the nearest-critter sensor. |
| Foxes merge into one pack | Fox soft collision; S6 can make each fox pick a different target if needed. |
| Training is too slow in pure Python | Fully vectorized numpy tick, no per-critter Python loops; profile in S4. |

## 13. Questions decided in S6 and S7a

- **Difficulty over generations: fixed.** Criterion S1 compares generation 0 with the final generation on the same farm, and the skill levels are picked from a fitness curve that assumes a fixed farm.
- **Fox turn-rate limit: none.** A limit of 0.1 rad per tick did not help the birds learn to escape, which was the reason to consider it. The birds needed a larger energy reserve instead (15 s rather than 10 s). The limit stays available as `foxes.max_turn`, off by default.
- **Rounds per generation: 1.** Two rounds per generation made learning more reliable, but doubled the training time. The larger bird reserve gave the same reliability with one round.
- **Scarcer food late in the round: no.** The field fills with apples late in the round, because fewer critters are left to eat them. A lower apple cap stopped the field from filling, but it did not make hunger matter late in the round. The survivors still live or die by escaping the foxes. The cap stays at 200.
- **New foxes during the round: yes, one every 20 s.** As the critters learned to escape, about a third of them lived to the 180 s tick cap, and the better they got, the longer the rounds would go on. A new fox now comes in through a corner every 20 s. With it, the mouse, the slowest species, no longer learned enough (×2.56 instead of ×3), so its speed went from 5.75 to 6.25, still below the rabbit's. Most rounds of a trained generation still reach the 180 s cap, but with about 1 critter in 11 alive instead of 1 in 3. Older runs, saved before this rule, still play without new foxes.
- **Foxes come in through a gate: yes (S7a).** With the new farm art came a gate in the middle of the bottom fence, and the foxes now use it instead of the four corners: no fox is on the field during the 3 s grace period, then the first four come in one at a time, 1 s apart, and each new fox comes in through the gate every 20 s. The gate opens for each of them, so the danger reads at a glance in a video. Trained with the S6 parameters unchanged, the critters still meet S1 on run seeds 0 and 1, with ×3.40 and ×3.45 for the weakest species, so no parameter was tuned. Runs trained before the gate have no `foxes.entry` and load with `corners`, so they still play as they were trained.
