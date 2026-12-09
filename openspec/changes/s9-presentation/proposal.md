# Proposal

## Why

The POC exists to teach how reinforcement learning works through a presentation (PRD goal G5). The material is ready: the reference run, the brain view, and the videos and charts from S8. What is missing is the deck itself. S9 builds it for a 10-minute talk to software engineers. The deck shows real numbers, real code and real genomes from the reference run, so nothing on a slide is made up.

## What Changes

- **The deck.** `presentation/index.html` is a reveal.js deck of 14 slides for a talk of about 11 minutes, in English, with a speaker note on each slide. It condenses the 15-item outline of PRD §9 by merging neighboring items, and adds two slides for newcomers before the brain, on how a neural network works and on activation functions:
  1. teaser video
  2. RL and fitness
  3. the farm and its species
  4. senses and fitness
  5. how a neural network works
  6. activation functions
  7. the brain
  8. the genome
  9. the generation loop
  10. crossover and mutation
  11. evolution in video
  12. fitness chart
  13. what each species learned
  14. limits and next steps
- **Selfish herd left out.** The question of whether a selfish herd emerged is no longer answered in the deck. Slide 14 mentions it as an open question.
- **Navigation bar.** A bar fixed under the slides holds a Previous button, a slide picker ("3 / 14", listing slide titles) and a Next button. The keyboard and reveal.js's speaker view (notes and a timer) keep working. reveal.js's own corner arrows are hidden.
- **Offline.** reveal.js 6.0.2 is vendored into `presentation/vendor/reveal.js/`: core, the black theme with its inlined fonts, and the notes and highlight plugins. The deck loads nothing from the network. Equations are plain HTML, because the math plugin fetches KaTeX from a CDN. Opened from the file system, the deck works without a server.
- **Videos.** The videos play inline: the teaser is generation 299, and slide 11 plays the 2 × 2 grid of generations 0, 10, 50 and 299. Each starts when its slide opens and stops when it closes. They are git-ignored (S8). When a video file is missing, its slide shows the `farm record` command that makes it, instead of a broken player.
- **`farm diagrams`.** A new command draws five SVG diagrams into `presentation/assets/diagrams/`, four of them from a run's last generation:
  - the 16 → 16 → 2 network of the best bird, its lines colored by the real weights, as in the brain view;
  - that bird's 306 genes as a strip, split into its four weight blocks;
  - a crossover of the two best birds;
  - a mutation of the child;
  - tanh, the brain's activation function, beside the sigmoid and ReLU.

  The last two run the real `crossover` and `mutate` functions with a fixed seed. Drawing the same run twice writes the same bytes, so the diagrams are committed. The conceptual diagrams, the RL loop, the single neuron and the generation loop, are HTML on their slides.
- **Real code.** Code slides show the batched forward pass (`brain.layers`) and the generation step (`genetic.next_generation`). A test checks that each snippet still appears, line for line, in its source file.
- **Every number checked.** Every number in the slide text and speaker notes is marked with the fact it states, such as the genome size, the generations, the species' trade-offs, the GA parameters and each species' improvement factor. A test checks each marked number against the reference run and its configuration. A number left unmarked fails the test.
- **Docs.** The PRD's presentation section (§9) gives the 14-slide outline for about 11 minutes, the navigation bar and the selfish herd as an open question. §8.4 lists `farm diagrams`. `docs/SLICES.md` S9 and `README.md` tell how to open and present the deck.

## Capabilities

### New Capabilities

- `presentation-deck`: the deck in `presentation/`:
  - its slides, outline and speaker notes;
  - the navigation bar and keyboard;
  - working offline from the file system;
  - videos that play per slide, and the notice when one is missing;
  - code snippets that match the source;
  - numbers that match the reference run.
- `genome-diagrams`: `farm diagrams`: the network, genome, crossover and mutation diagrams it draws from a run's best genomes, their look, the files it writes, and that they are reproducible.

### Modified Capabilities

- `farm-viewer`: the `farm` command also offers `diagrams`.
- `reference-run`: the diagrams can be made from `reference/` alone, byte-identical to those committed.

## Impact

- New code: `src/farm/diagrams.py` (matplotlib, reusing the brain view's colors and sensor labels, and the real GA functions), the `diagrams` subcommand in `cli.py`, and tests: `tests/test_diagrams.py`, and `tests/test_deck.py` for links, offline use, snippets and facts.
- New files: `presentation/index.html`, `presentation/deck.css`, `presentation/deck.js`, `presentation/vendor/reveal.js/` (about 1.7 MB), `presentation/assets/diagrams/*.svg`, and `presentation/assets/farm.png` (one frame of the reference run from `farm snapshot`, about 0.8 MB).
- Docs: `README.md` (presenting the deck, `farm diagrams`), the PRD (§8.4 and §9; §11 criterion S5 measured as met), and `docs/SLICES.md` (S9).
- No new Python dependency. reveal.js is vendored, not installed: nothing in the Python package depends on it.
- The simulation, training, videos and charts do not change.
