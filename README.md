# Farm

A neuroevolution proof of concept. Critters of three species live on a fenced farm, eat apples and flee foxes. Each critter has its own small neural network, and a genetic algorithm breeds the best survivors of every round into the next generation. The goal is to teach how reinforcement learning works through videos of the critters evolving.

- What the POC must do and why: [docs/PRD.md](docs/PRD.md)
- Delivery order, slice by slice: [docs/SLICES.md](docs/SLICES.md)

Current state: slice S9. Critters of three species sense, think with neural networks, move, eat, starve and get caught by scripted foxes, which come in through a gate in the fence, four at first and one more every 20 seconds. A round ends on its own and scores each critter by how long it lived, and `farm train` evolves the networks over generations, one genetic algorithm per species. Any saved generation, or one of a run's five skill levels, can be replayed in a window on a cartoon farm, with stars over the elites, the highlighted critter's sensor lines and its brain view. `farm eval` measures how much longer evolved critters live, on rounds that training never plays. The farm's parameters are tuned so that every species learns: in the [reference run](#the-reference-run) kept in `reference/`, critters of generation 299 live 3.4 to 3.9 times longer than those of generation 0. For the slides, `farm record` writes any round as a 1920 × 1080 video, with the milestone generations side by side in a grid, `farm plot` draws how each species learned, and `farm diagrams` draws the network, the genome, crossover and mutation, and the activation functions. The talk itself is a 14-slide reveal.js deck in `presentation/`, about 11 minutes, that opens offline from the file system ([Presenting](#presenting)).

## Setup

Requires [uv](https://docs.astral.sh/uv/). It installs Python 3.12 and the dependencies into `.venv/`:

```sh
uv sync
```

Recording videos (`farm record`) also needs [ffmpeg](https://ffmpeg.org) on the PATH.

## Commands

Watch the farm with apples only, in a window that fits your screen. Close the window or press Esc to quit:

```sh
uv run farm watch --empty
uv run farm watch --empty --seed 7 --scale 0.5
```

Watch one round with 120 critters (40 birds, 40 rabbits, 40 mice) with random generation-0 brains. For 3 seconds no fox is on the field; then the gate in the bottom fence opens and four foxes come in one at a time, 1 second apart, and chase the nearest critter; after each catch a fox rests for one second. Every 20 seconds after that, the gate opens again for one more fox, so the farm gets more dangerous as the round goes on. The critters wander, bump into each other, and some eat, but most starve or get caught: nobody has evolved yet. The round ends when every species is down to 2 critters or fewer, or after 180 simulated seconds (5400 ticks); the window then stops on the last frame until you close it. The HUD shows the tick, the apples, the critters alive per species, the deaths by cause, and why the round ended. One critter is highlighted, with lines to what its sensors read (see [Watching a run](#watching-a-run) for the keys):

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
gen    0  bird    best  1425.0  mean   615.2  median   529.0  apples  4.25  caught  16  starved  22  ticks  1425
```

`--set PARAM=VALUE` changes one configuration parameter for that run, by section and name, or for a species by its name; repeat it for more. The run's `config.json` records the values, so replays and evaluations of the run use them too:

```sh
uv run farm train --generations 100 --name slow-foxes --set foxes.speed=4.0 --set foxes.count=3
uv run farm train --generations 100 --name hungry --set critters.species.mouse.max_energy_s=20
```

The parameters and their defaults are in `src/farm/config.py`. An unknown parameter or an invalid value is a usage error, and no run directory is created.

`best`, `mean` and `median` are the species' fitness (ticks alive); `apples` is the mean apples eaten per critter; `caught` and `starved` count the deaths by cause; `ticks` is the round length. Generation 0 uses the same brains as `farm watch --random --seed <seed>`, and the same seed always produces the same run. Ctrl+C stops a run; every finished generation stays saved.

At the end, the run picks its five skill levels and prints them, then the time per round:

```text
levels: dumb 0, medium 18, ok 25, good 40, best 49
```

Each run writes a directory under `runs/` (git-ignored; `--runs-dir` changes it):

```text
runs/20261202-143005_first/
  config.json               every parameter used, the run seed, generations and name
  metrics.csv               one row per generation per species, the columns above
  generations/gen_0000.npz  each species' genomes as they played, their fitness, the round
                            seeds, and every critter's result in every round
  best.npz                  the top 2 genomes of each species in the last generation
  levels/1_dumb.npz         the five skill levels, each a full copy of one generation file
  ...
  levels/5_best.npz
```

### Skill levels

A run of 300 generations is too many to browse, and its `generations/` folder takes about 45 MB. The five skill levels are a small fixed set of brains, from clueless to evolved, that can be kept on their own (about 150 KB each):

| Level | Generation |
| --- | --- |
| `dumb` | 0: random brains |
| `medium` | the first generation whose learning progress reaches 25% |
| `ok` | ... reaches 50% |
| `good` | ... reaches 75% |
| `best` | the last generation; its elites are the genomes in `best.npz` |

Learning progress follows each species' mean fitness, smoothed over the 4 generations on each side, from its generation-0 value (0%) to its smoothed value at the last generation (100%), averaged over the species that gained. The levels are spaced by what the critters learned, not by time: if a run learns most of what it will in its first 60 generations, `ok` and `good` come from those. With one round per generation, a single generation can be lucky or unlucky, which the smoothing keeps from choosing the level.

`farm train` writes the levels when it ends, also after Ctrl+C. `farm levels` writes them again, for a run trained before levels existed, or picks the five generations by hand (`last` is the last saved generation):

```sh
uv run farm levels --run runs/20261202-143005_first
uv run farm levels --run runs/20261202-143005_first --gens 0,5,12,30,last
```

A run whose `generations/` folder was deleted still has the generations its levels hold: `--gen 0`, `--gen last` and `farm eval` read them from `levels/`.

## Watching a run

Replay any saved generation of a run, with the run's own configuration. By default it plays the generation's saved round seed: exactly the round it was scored on in training, with the same deaths at the same ticks. `--seed` plays the same brains in another round:

```sh
uv run farm watch --run runs/20261202-143005_first --gen 0
uv run farm watch --run runs/20261202-143005_first --gen last
uv run farm watch --run runs/20261202-143005_first --gen last --seed 7
```

Replay one of the five [skill levels](#skill-levels) the same way, or the best mix: a round in which each species fields 8 critters from each level (the `best` level's 2 elites, 6 of their siblings, and 8 each from `good`, `ok`, `medium` and `dumb`), to see how the elites do against every level:

```sh
uv run farm watch --run runs/20261202-143005_first --level ok
uv run farm watch --run runs/20261202-143005_first --best
```

What the window shows:

- A gold star over each elite: the top 2 of each species in that generation's ranking, which the genetic algorithm copies unchanged into the next generation. In the last generation they are the genomes in `best.npz`. In the best mix, only the `best` level's elites wear one.
- One highlighted critter in a magenta ring, by default the top elite of the birds, with a line to each target its sensors read: its nearest apple (red), the two nearest foxes (orange), the nearest point on the fence (dark gray) and its nearest neighbor (cyan). If it dies, the highlight moves to the next-ranked living critter of its species.
- The HUD starts with what is playing (`gen 25`, `gen 25 (ok)` or `best mix`) and ends with `paused` and the speed when they apply.

| Key | Action |
| --- | --- |
| space | pause and resume |
| `+` / `-` | double or halve the speed, from ×0.25 to ×8 |
| `r` | restart the round from tick 0 (also after it ended) |
| `h` | highlight the next species; after the mice, nobody; then the birds again |
| `b` | show or hide the highlighted critter's brain view |
| `g` | show or hide the energy gauges |
| Esc | quit |

The brain view shows the highlighted critter's neural network at work. `--brain` starts the window with it on, and `b` shows or hides it:

```sh
uv run farm watch --run reference --level best --brain
```

- **Where it goes.** If the screen has room for it at the field's scale, such as a 5120 × 1440 monitor, the window gets a 760-pixel side panel for it to the right of the field (2910 × 1200 at full size). Otherwise, on a laptop for example, the view is drawn over the field's bottom-right corner, on a dark background the field shows through. The window keeps its size when `b` hides the view.
- **Layout.** A header names the species and the critter's rank, with a star for an elite. Below it are three columns, left to right: the 16 inputs, the 16 hidden neurons and the 2 outputs. The inputs are grouped by sensor: apple, fox 1, fox 2, fence and neighbor, then energy. Each sensor has three rows, sin, cos and proximity, labeled by what they mean: left-right (red left, blue right), behind-ahead (red behind, blue ahead) and far-near (gray far, blue near). Each group's label sits next to a mark in the color of its sensor line; energy's mark is a small energy gauge.
- **Nodes.** A node's color shows its value right now: gray at 0, shading to blue toward +1 and to red toward -1. The inputs are exactly what the critter senses at this tick. A target that is not there, such as an apple when none are left, reads 0 and stays gray.
- **Lines.** Every line is one weight: blue if positive, red if negative, thicker and more opaque as it grows, up to a magnitude of 2. The lines stay the same while the view shows the same critter.
- **Outputs.** Turn shows its value and direction: `+0.50 right` means that on the next tick the critter turns right at half its maximum turn rate. Throttle shows the fraction of top speed the critter moves at.
- **Which critter.** The view follows the highlight. `h` switches it to the next species, and when the highlighted critter dies the view shows the next one. With nobody highlighted, it shows nothing.

`--until-all-dead` plays the round until every critter is dead: no 180 s tick cap, and no end while a species still has critters alive. Until the tick the round would have ended, it is the same round. New foxes keep coming every 20 seconds, so it always ends; the HUD then says `no critters left`. It works with `--random` and `--run`:

```sh
uv run farm watch --run reference --best --until-all-dead
```

`farm snapshot` takes the same `--run`, `--gen`, `--level`, `--best`, `--seed`, `--until-all-dead` and `--brain` options, and draws the stars and the highlighted bird. With `--brain`, the brain view is always drawn over the bottom-right corner, so the PNG stays one 2150 × 1200 frame:

```sh
uv run farm snapshot --run runs/20261202-143005_first --gen last --ticks 300 --out out/last.png
uv run farm snapshot --run reference --level best --brain --ticks 300 --out out/brain.png
```

## Evaluating a run

Measure how long the critters of some generations live, on rounds that training never plays (success criterion S1 in PRD §11). Each listed generation plays alone on the farm, with all of its genomes and the run's configuration, one round per evaluation seed. The evaluation seeds are the same for every run, so runs can be compared:

```sh
uv run farm eval --run runs/20261202-143005_first
uv run farm eval --run runs/20261202-143005_first --gens 0,25,last --seeds 20 --out out/eval.csv
```

`--gens` lists the generations, each a number or `last` (default `0,last`); `--seeds` sets the rounds per generation (default 10). It prints one row per generation per species, as each generation finishes, then the improvement of each species from the first listed generation to the last:

```text
eval: runs/20261202-190544_s4-check, 10 seeds
 gen  species   life (s)       apples  caught  starved  alive  round (s)
   0  bird       11.9 ± 0.6      1.34     7.5     32.4    0.1       45.5
   0  rabbit     20.5 ± 1.3      1.52    19.8     19.1    1.1       45.5
   0  mouse      26.5 ± 1.3      1.39    34.8      3.4    1.8       45.5
  49  bird       15.6 ± 1.2      4.24    18.5     21.4    0.1       89.4
  49  rabbit     24.7 ± 2.8      3.44    28.4     11.1    0.5       89.4
  49  mouse      52.8 ± 4.7      6.62    20.2     11.5    8.3       89.4
improvement, gen 0 to 49 (criterion S1: ×3 for every species):
  bird    ×1.31  not met
  rabbit  ×1.21  not met
  mouse   ×2.00  not met
criterion S1: not met for bird, rabbit, mouse
```

`life` is the mean lifetime of the species' critters over every round, ± its spread across rounds; `apples` is apples eaten per critter; `caught`, `starved` and `alive` count critters per round by how their round ended; `round` is the round length. `--out` also writes the rows as CSV, with times in ticks.

## Recording videos

`farm record` plays a round without opening a window and writes it as an `.mp4` for the slides: H.264, 1920 × 1080, 30 frames per second, which any current browser plays. It takes the same rounds as `farm snapshot`: `--random`, or `--run` with `--gen`, `--level` or `--best`, and `--seed` and `--until-all-dead`. One tick is one frame, so the video plays in real time, from tick 0 to the end of the round, and the last frame stays on screen for 3 seconds. It needs [ffmpeg](https://ffmpeg.org) on the PATH (`brew install ffmpeg` on macOS).

```sh
uv run farm record --run reference --level best --out best.mp4
uv run farm record --run reference --gen last --highlight rabbit --out rabbit.mp4
uv run farm record --random --seed 3 --no-brain --out random.mp4
uv run farm record --run reference --milestones --grid
```

- **The frame.** The field fills the width, 1920 × 1072 between black bars 4 pixels tall, and shows what the watch window shows at the start: the HUD, the stars, the energy gauges, and the highlighted critter with its sensor lines.
- **Brain view.** It is on by default, over the bottom-right corner, drawn at the video's own resolution (640 × 400) so its labels stay sharp. `--highlight SPECIES` picks the species whose critter is highlighted (default: the first, bird), and `--no-brain` leaves the view out.
- **Time and size.** A full 180 s round takes about 50 s to record on an Apple M5 Max and makes a file of about 35 MB. The reference run's four milestones and its grid take 3 to 4 minutes, about 115 MB in all.
- **Milestones.** `--milestones` records one video per generation of a run, with each generation's saved round seed, into `--out-dir` (default `presentation/assets/videos/`), named `gen_0000.mp4`, `gen_0010.mp4` and so on. Without a list it records generations 0, 10, 50 and the last; give your own as `--milestones 0,40,last`. Every generation is checked before any video is written.
- **Grid.** With four milestones, `--grid` also records `grid.mp4`: the four rounds side by side in a 2 × 2 grid, in list order from the top left, all starting at once. Each cell is labeled with its generation and shows the farm, the critters with their elites' stars, and the foxes, without the HUD, gauges, highlight or brain view, which would be too small to read. When a cell's round ends, the cell keeps its last frame and its label says when the round ended. The grid lasts as long as the longest round, plus 3 seconds.
- **Not in git.** Videos are git-ignored (`*.mp4`). Recording the same round again draws the same frames, so a deleted video is rebuilt by running its command again. If anything fails, or you press Ctrl+C, no half-written video is left behind.

## Charts

`farm plot` draws a run's charts for the slides from its `metrics.csv`. It needs no saved generation, so it works on a run that is still training:

```sh
uv run farm plot --run reference
uv run farm plot --run runs/20261202-143005_first --out-dir out/charts --milestones 0,20,last
```

It writes three charts into `--out-dir` (default `presentation/assets/charts/`), each as an `.svg` and a 1920 × 1080 `.png`, on a dark background to match the slides:

- **`fitness`**: seconds alive per generation, one panel per species: the best, mean and median critter, under a dashed line at the round cap (180 s), the most a critter can live.
- **`deaths`**: how each generation's 40 critters per species ended their round, stacked: caught by a fox, starved, or still alive at the end.
- **`apples`**: the mean apples eaten per critter, one line per species.

With one round per generation, values jump from one generation to the next, so each series is drawn twice: each generation's value, faint, and its average over 9 generations, solid (the `deaths` bands show the average only). Thin dotted lines mark the generations of the milestone videos, 0, 10, 50 and the last by default; give the same list as to `farm record` with `--milestones 0,40,last`. A milestone past the run's last generation is an error, and nothing is written.

Plotting the same run twice writes the same bytes, so the reference run's charts are committed and only change when its data does.

## Diagrams

`farm diagrams` draws five diagrams for the slides, four of them from a run's best genomes, those of its last generation in `best.npz`:

```sh
uv run farm diagrams --run reference
uv run farm diagrams --run runs/20261202-143005_first --out-dir out/diagrams
```

It writes them into `--out-dir` (default `presentation/assets/diagrams/`), as SVG on the slides' dark background:

- **`network`**: the best bird's brain, 16 inputs grouped by sensor, 16 hidden neurons and the turn and throttle outputs, with one line per weight. As in the brain view, a line is blue for a positive weight and red for a negative one, and the larger the weight, the thicker and brighter the line.
- **`genome`**: the same bird's 306 genes, colored by value: its four blocks in their matrix shapes (input to hidden weights, hidden biases, hidden to output weights, output biases), then the same genes as one flat vector, which is what crossover and mutation work on.
- **`crossover`**: the two best birds and a child made by the training's own crossover, over genes 0 to 23, each child gene marked with the parent it came from.
- **`mutation`**: that child before and after the training's own mutation, with the mutated genes outlined.
- **`activations`**: tanh, the brain's activation function, beside two other common ones, the sigmoid and ReLU, on the same scale, each with its formula and its output's limits. It is the same for every run.

Crossover and mutation use a fixed seed, so drawing the same run twice writes the same bytes, and the reference run's diagrams are committed. A run without `best.npz` (one still training) is an error, and nothing is written.

## Presenting

The talk's deck is `presentation/index.html`. It opens from the file system, with no web server and no network: reveal.js is copied into `presentation/vendor/`, and every image and video is a file in `presentation/assets/`.

Its fourteen slides follow the outline in [PRD §9](docs/PRD.md#9-presentation), for a talk of about 11 minutes, and each has a speaker note.

1. Record the videos once per clone, since they are not in git. It takes 3 to 4 minutes:

   ```sh
   uv run farm record --run reference --milestones --grid
   ```

   Until then, each video slide names its missing file and shows this command in place of the player.
2. Open `presentation/index.html` in Chrome: double-click it, or run `open -a "Google Chrome" presentation/index.html` on macOS.

During the talk:

- **The bar** under the slides has ◀ Previous, a picker that lists every slide by number and title, the position (`2 / 14`) and Next ▶.
- **Keys.** The arrow keys, space, Page Down and Page Up move one slide. F makes the page full screen, bar included, and Esc leaves full screen.
- **Speaker view.** S opens it in a second window, with the current slide's note, the next slide and a timer, and it follows the deck. Allow pop-ups if Chrome asks.
- **Videos** play without sound, from their start, when their slide opens, and stop when it closes.
- **Reloading** the page stays on the current slide, because the address names it.

Present from Chrome, where the speaker view works from the file system. If another browser refuses to open it, serve the folder and open the address it prints:

```sh
uv run python -m http.server --directory presentation
```

### Editing the deck

`tests/test_deck.py` keeps the deck true to the code and the reference run:

- Every number on a slide or in a note is marked with the fact it states, as in `<span data-fact="genome_size">306</span>`, and must equal what the test computes from `reference/` and its configuration. Any other digit fails the test, outside code and the equations' subscripts, so a number that is not data is written as a word: "three species".
- Every code block names its file, as in `<code data-source="src/farm/neuro/brain.py">`, and its lines must be that file's lines, in order. A line of `...` stands for lines left out, and a block may be shown dedented as a whole.
- Nothing loads from the network, and every file the deck names is in `presentation/`.

`presentation/assets/farm.png`, on slide 3, is a frame of the reference run's best mix, and a test keeps it equal to a fresh one. Remake it after a change to the art or the simulation:

```sh
uv run farm snapshot --run reference --best --ticks 600 --out presentation/assets/farm.png
```

## The reference run

`reference/` keeps one run of 300 generations, trained with the default configuration and run seed 0: its `config.json`, `metrics.csv`, `best.npz` and five skill levels, plus `eval.csv` from `farm eval`. Of the `generations/` folder (about 45 MB), it keeps only generations 10 and 50, the milestones of the videos that no level holds. The brain view, the videos, the charts and the presentation start from this run.

Watch it like any run:

```sh
uv run farm watch --run reference --level best
uv run farm watch --run reference --level dumb
uv run farm watch --run reference --best
```

Its levels are generations 0, 12, 40, 94 and 299, and with generations 10 and 50, `--gen` takes those seven numbers or `last`. With `--until-all-dead`, the `best` level's round goes on to 264 s, with 17 foxes at the end, and the best mix's to 141 s.

Its evaluation, `reference/eval.csv`, meets criterion S1 for every species:

```text
eval: reference, 10 seeds
 gen  species   life (s)       apples  caught  starved  alive  round (s)
   0  bird       21.1 ± 0.9      4.75    19.8     19.7    0.5       50.0
   0  rabbit     21.9 ± 1.1      3.30    26.5     12.8    0.7       50.0
   0  mouse      28.5 ± 0.7      3.65    36.1      1.9    2.0       50.0
 299  bird       82.3 ± 8.0     50.82    31.3      5.7    3.0      179.2
 299  rabbit     74.4 ± 9.3     24.12    26.7     10.9    2.4      179.2
 299  mouse     101.7 ± 8.5     28.00    28.2      6.8    5.0      179.2
improvement, gen 0 to 299 (criterion S1: ×3 for every species):
  bird    ×3.90  met
  rabbit  ×3.40  met
  mouse   ×3.57  met
criterion S1: met for every species
```

Generation 0's round ends after 50 s, when almost every critter is dead. In generation 299 a bird eats 51 apples instead of 5. By 180 s twelve foxes have come in through the gate, and about 10 of the 120 critters are still alive when the round reaches its cap.

To train it again, run the commands below and copy the files into `reference/`. Training takes about 11 minutes on an Apple M5 Max (2.25 s per round), and the evaluation about 40 s. The same commands rebuild the same run, byte for byte, including its `generations/` folder if you want to watch other generations.

```sh
uv run farm train --generations 300 --name reference
d=$(ls -d runs/*_reference | tail -1)
uv run farm eval --run $d --out $d/eval.csv
cp $d/config.json $d/metrics.csv $d/best.npz $d/eval.csv reference/
cp $d/levels/*.npz reference/levels/
cp $d/generations/gen_0010.npz $d/generations/gen_0050.npz reference/generations/
```

`tests/test_reference.py` checks that `reference/` still matches the code: its configuration equals the defaults, its `best` level and generations 10 and 50 replay to their saved results, the fitness of generations 10 and 50 agrees with `metrics.csv`, and its evaluation meets criterion S1. When a change alters the defaults or the simulation, those tests fail: train the reference run again.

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
| `src/farm/levels.py` | Choosing a run's five skill levels and saving them in `levels/` |
| `src/farm/evaluation.py` | `farm eval`: the evaluation seeds, playing generations on them, the improvement and criterion S1 |
| `src/farm/replay.py` | What a window or snapshot plays: a generation, a level, the best mix, random brains or the empty farm, with its elites and rank order |
| `src/farm/app.py` | The watch window with its playback keys, and headless snapshots |
| `src/farm/record.py` | `farm record`: rounds rendered off-screen to `.mp4`, and the milestone grid |
| `src/farm/charts.py` | `farm plot`: the fitness, deaths and apples charts |
| `src/farm/diagrams.py` | `farm diagrams`: the network, genome, crossover and mutation diagrams |
| `src/farm/cli.py` | The `farm` command |
| `assets/` | The farm's art (grass, dirt, fence, gate) and the sprites |
| `presentation/` | The reveal.js deck (`index.html`, `deck.css`, `deck.js`), its assets and the vendored reveal.js |
| `openspec/` | One OpenSpec change per slice |
