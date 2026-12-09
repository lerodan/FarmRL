# Design

## Context

See proposal.md for why. What exists and shapes the approach:

- **Media from S8.**
  - `presentation/assets/charts/` holds the committed charts.
  - `presentation/assets/videos/` holds `gen_0000`, `gen_0010`, `gen_0050`, `gen_0299` and `grid.mp4` once `farm record --run reference --milestones --grid` has run. They are git-ignored.
  - The charts module already sets up a deterministic matplotlib style (`farm.charts.STYLE`) on the dark surface `#191919`.
- **The brain view** (`render/brain_view.py`) defines the network's colors: positive `#338ced`, negative `#eb6263`, neutral `#383838`. It also defines its sensor groups (`GROUPS`), row labels (`ROW_LABELS`: left-right, behind-ahead, far-near) and `FULL_WEIGHT` (2.0). It imports pygame.
- **Genomes.**
  - `Run.best()` reads `best.npz`: the two best genomes per species of the last generation (299 in `reference/`), each 306 float32 genes.
  - `brain.unflatten` splits a genome into `w1` (16 × 16), `b1` (16), `w2` (16 × 2) and `b2` (2).
  - `genetic.crossover(first, second, rng)` and `genetic.mutate(genes, rng, rate, std)` are the operators training uses. The reference run's rate is 0.1 and its noise 0.2.
- **Numbers.**
  - `reference/eval.csv` with `evaluation.read_csv` and `improvements` gives the S1 factors: ×3.90, ×3.40 and ×3.57.
  - `config.json` gives every farm and GA parameter.
  - `metrics.csv` gives the 300 generations.
- **reveal.js.** The latest version is 6.0.2, about 6 MB unpacked on npm. Its `dist/` holds:
  - UMD builds that define the globals `Reveal`, `RevealNotes` and `RevealHighlight`;
  - `reveal.css` (54 KB), `reveal.js` (119 KB) and `theme/black.css` (575 KB, fonts inlined as data URIs);
  - `plugin/notes.js` (68 KB), `plugin/highlight.js` (921 KB) and `plugin/highlight/monokai.css`.

  `plugin/math.js` loads KaTeX or MathJax from `cdn.jsdelivr.net`.
- **Tools.** Chrome 158 is installed, which allows headless screenshots of each slide during implementation. Node and npm are available to fetch the reveal.js package once.
- **Decided with the user:** a talk of about 11 minutes in 14 slides (twelve at first, for 10 minutes, then two slides for newcomers before the brain: how a neural network works, and activation functions); slide 2 explains how fitness is computed rather than gradient methods, reveal.js plus a navigation bar, no selfish herd, and diagrams generated from the real run.

## Goals / Non-Goals

**Goals:**
- A deck that opens by double-click from a fresh clone, offline, in Chrome, Firefox or Safari.
- Each slide fits about 50 seconds of talk, and its speaker note is what to say in that time.
- Nothing on a slide can drift from the repository unnoticed: numbers, code and diagrams are each checked by a test.

**Non-Goals:**
- A build step or a Node toolchain in the project. The deck is static files. reveal.js is copied in once, not installed.
- Fragments (step-by-step reveals) and slide animations. With no fragments, Next and the arrow keys always move a whole slide, so the slide picker and "N / 14" stay true.
- PDF export, a live demo inside the deck, interactive diagrams, and a Portuguese version.
- Testing the deck's JavaScript in a browser from pytest. The navigation bar is checked by hand and with headless screenshots (see Risks).

## Decisions

### 1. Files

```
presentation/
  index.html            the 14 slides and their notes, written by hand
  deck.css              the theme on top of reveal.js: palette, layout, navigation bar
  deck.js               reveal.js setup, the navigation bar, video playback and missing videos
  vendor/reveal.js/     reveal.js 6.0.2 as shipped: reveal.js, reveal.css, reset.css,
                        theme/black.css, plugin/notes.js, plugin/highlight.js,
                        plugin/highlight/monokai.css
  assets/charts/        from `farm plot` (S8), committed
  assets/diagrams/      from `farm diagrams`, committed
  assets/farm.png       one frame of the reference run, from `farm snapshot`, committed
  assets/videos/        from `farm record` (S8), git-ignored
```

The vendored files are copied unchanged from `npm pack reveal.js@6.0.2`, and each keeps its own header. Only the files above are copied, about 1.7 MB.

*Alternatives:* load reveal.js from a CDN, which is not offline. Add a `package.json` and `npm install`, which brings a second toolchain for seven static files.

### 2. Layout: the deck above the bar

`index.html` has two siblings in `body`:
- `div.reveal` (embedded mode), whose height is the window minus the bar;
- `nav.deck-bar`, 56 px tall, fixed at the bottom.

reveal.js is configured as follows:
- `width: 1920`, `height: 1080`, so 1080p videos and charts are drawn 1:1 and everything scales together;
- `margin: 0.04` and `embedded: true`;
- `controls: false` (the bar replaces the corner arrows), `progress: false` and `slideNumber: false` (the bar shows the position);
- `hash: true`, so reloading stays on the slide;
- `transition: "fade"` and `center: false`;
- plugins `RevealNotes` and `RevealHighlight`.

Slides are one flat row of `section`s, with no vertical stacks.

*Alternative:* overlay the bar on a full-window deck and reserve space with a larger margin. Embedded mode keeps the slide's scaling honest about the space it really has.

### 3. Navigation bar (`deck.js`)

- **The bar.**
  - `◀ Previous` calls `Reveal.prev()`. `Next ▶` calls `Reveal.next()`.
  - Between them, a `<select>`. Its options are built when reveal.js is ready, one per slide, from each slide's title: `3 · The farm`. A label after it reads `3 / 14`.
- **Moving.** Choosing an option calls `Reveal.slide(i)`.
- **Staying in step.** On `ready` and `slidechanged`, the select's value, the label and the buttons' `disabled` state follow `Reveal.getIndices().h` and `Reveal.getTotalSlides()`. Previous is disabled on the first slide and Next on the last.
- **Keyboard.** After any click or choice, the control calls `blur()`. Otherwise a focused `<select>` would capture the arrow keys and space, and the keyboard would stop moving slides. While a bar control does have focus (reached with Tab), reveal.js's `keyboardCondition` leaves the keys to that control, so a key never acts on both the control and the deck.
- **Full screen.** F makes the whole page full screen, bar included. In embedded mode, reveal.js's own F would make only the slides full screen and hide the bar.
- **Speaker view.** Its preview frames load the deck with `?receiver`. There, `deck.js` hides the bar and plays no video.
- **Look.** The bar uses the deck's ink and surface colors. Its labels are in English, like the deck.

### 4. Videos (`deck.js`, not `data-autoplay`)

- **Markup.** Each video slide holds `<video src="assets/videos/…" muted playsinline preload="metadata">`.
- **Playback.** On `slidechanged`, `deck.js` pauses every video. It sets `currentTime = 0` and calls `play()` on those in the current slide. Doing this ourselves makes "start from the beginning, stop on leaving" explicit, instead of depending on reveal.js 6's media defaults.
- **Missing files.** On an `error` event, or a video whose `error` is already set when `deck.js` starts, the video is replaced by a box. (`networkState` is not checked: it reads `NETWORK_NO_SOURCE` while the browser is still choosing the source, so it would flag videos that are only loading.) The box names the file and shows `uv run farm record --run reference --milestones --grid`.
- **Missing-file text.** The box's text is written by `deck.js` from the video's `src`, so `index.html` holds no extra numbers to check (decision 8).

### 5. The 14 slides

About 45 seconds each. The facts column names what decision 8 checks.

| # | Title | Shows | Facts |
|---|---|---|---|
| 1 | Critters that learn to survive | `gen_0299.mp4`, full slide, with the title over it | last generation |
| 2 | Learning by evolution | The RL loop in HTML: agent and environment, observation, action and reward, the policy. The reward here is fitness, `fitness = ticks alive`, on a timeline from the round's start to starving or being caught; a critter alive at the end scores the round's length. How evolution uses it: one number per critter, known when its life is over, ranked, the best breed. Gradient methods are not explained: newcomers would meet a method the POC does not use. | ticks per second; round cap |
| 3 | The farm | `farm.png` and the rules: apples, energy, foxes through the gate, the round's end. A table of the three species against the fox: speed, energy per apple, reserve. | per-species speed, energy and reserve; fox speed and count; new fox interval; grace; round cap; end-alive |
| 4 | No instructions | The 16 senses, grouped: apple, two foxes, fence and neighbor, each left-right, behind-ahead and far-near, plus energy. Fitness, from slide 2, is the only score. "We never told them to eat." | input count |
| 5 | How a neural network works | For newcomers, before the brain: one neuron in inline SVG. Two senses, where the apple is and where the fox is, with a positive and a negative weight, a bias, the sum squashed by tanh into the turn; a positive weight turns the critter toward the apple, a negative one away from the fox (the sign convention of `senses.py`). Its equation in HTML, and three cards: a neuron, a network of layers, learning as finding the weights. | none |
| 6 | Activation functions | For newcomers: `activations.svg`, tanh beside the sigmoid and ReLU on one scale, each with its formula, its limits and where it is used. Why tanh here: the turn goes both ways, negative left and positive right, bounded by the maximum turn rate; the throttle is `(tanh + 1) / 2`. | none |
| 7 | The brain | `network.svg` beside the forward pass written out in HTML: one hidden neuron as a column sum, a weight times each sense (apple left-right, apple behind-ahead, …, energy) plus a bias, inside tanh; then the turn as the same sum over the hidden values. Below, the batched `layers` code: each `einsum` is all those sums at once, for every critter. | inputs, hidden, outputs; critters per round |
| 8 | The genome | `genome.svg` and the sum 16×16 + 16 + 16×2 + 2 = 306; generation 0 is N(0, 0.5) | the four block sizes; genome size; init std |
| 9 | The generation loop | The loop in HTML: play a round, rank, keep the elites, pick parents, crossover, mutate. Once per species. `next_generation` code. | elites; parent pool; critters per species |
| 10 | Crossover and mutation | `crossover.svg` above `mutation.svg` | mutation rate; mutation noise |
| 11 | Evolution in video | `grid.mp4`, full slide | milestone generations (in the note) |
| 12 | Fitness over the generations | `assets/charts/fitness.svg`, full slide | generations |
| 13 | What each species learned | Mean lifetime in generation 0 and in the last generation, per species, on the evaluation seeds, and the factor. One line on each species' behavior. The rabbit learns slowest. | lifetimes; factors; seeds; first and last generation |
| 14 | Limits and next steps | NEAT (evolving the topology), co-evolving the foxes, comparing with PPO, the same brain in another game. The selfish herd is an open question. | none |

Slides 11 and 12 fill the whole slide with the grid video and the chart. Their titles are visually hidden: the slide picker and screen readers still get them, but a title box would cover the grid's "Generation 0" label or the chart's own title.

Slides 1 and 11 cannot be read in 50 seconds of video. The grid runs about 3 minutes. The notes say to talk over the video and move on, and the video stops when the slide closes.

`assets/farm.png` is the one new still image. It comes from `farm snapshot --run reference --best --ticks 600` and is committed. README documents how to remake it.

### 6. Equations and code

- **Equations.** Equations are HTML (`<i>`, `<sub>`, `·`, `tanh`) in a serif italic style. The math plugin needs a CDN, and a few short equations do not need a TeX engine. The brain's hidden-neuron sum is a CSS grid, a term per row, so the plus signs, the weights and the senses line up as in a column addition.
- **Code markup.** Code slides use `<pre><code class="language-python" data-source="src/farm/neuro/brain.py">`, highlighted by the vendored highlight plugin. The code is escaped HTML.
- **Shortened snippets.** A line that is exactly `...` (any indentation) stands for omitted lines. Each run of lines between `...` must appear in the source file contiguously, line for line, and the runs in the order shown. A run may be shown dedented as a whole: every line lacks the same leading spaces. Every line shown is still real.
- **Bodies, not signatures.** The `def` lines of `layers` (85 characters) and `next_generation` (92) do not fit a code column at a readable size, about 21 px. Each slide shows the function's body, dedented, and a caption above it names the function and its file.

### 7. `farm diagrams` (`src/farm/diagrams.py`)

- **Module.** `write_diagrams(run, out_dir) -> list[Path]` mirrors `charts.write_charts`:
  - matplotlib's `Figure` API under `rc_context(charts.STYLE)`, on the deck's surface;
  - `savefig(format="svg", metadata={"Date": None})`, with `svg.hashsalt` and text as paths;
  - SVG only: the slides scale them.
- **Shared constants.** Colors, sensor groups, row labels and `FULL_WEIGHT` are imported from `render/brain_view.py`, so the diagram and the brain view in the videos cannot disagree. The cost is that `farm diagrams` imports pygame (no window opens).
- **Genomes.** Taken from `run.best()`, first species (bird): `genomes[0]` is drawn in `network` and `genome`; `genomes[0]` and `genomes[1]` are the crossover's parents. `DiagramError` is raised when `best.npz` is missing.
- **`network`.** Three columns of nodes:
  - 16 inputs in six groups with gaps, labeled by group and row as in the brain view;
  - 16 hidden;
  - 2 outputs, labeled turn and throttle.

  The 288 lines are colored by sign, with opacity and width growing with the square of `min(|w| / FULL_WEIGHT, 1)`, drawn weakest first so the strong ones sit on top. The square, where the brain view grows linearly, keeps the weak weights in the background so the strong ones show the network's structure at slide size. Each line's gid names its weight: `weight-w1-i-j` or `weight-w2-j-k`.
- **`genome`.**
  - Top row: the four blocks drawn in their matrix shapes, colored red–gray–blue clipped at ±`FULL_WEIGHT`:
    - `w1` as 16 rows (inputs) × 16 columns (hidden), its genome order row by row;
    - `b1` as one row of 16;
    - `w2` as 16 × 2;
    - `b2` as 1 × 2.

    Each is labeled with its name and gene count.
  - Bottom row: the same 306 genes flattened into one strip, with brackets at the block boundaries and "306 genes". This shows that the matrices are one vector.
- **`crossover`.**
  - A window of the first 24 genes, enough to read at slide size, labeled "genes 0–23 of 306".
  - Rows: parent A, parent B, and the child, each cell showing its value to two decimals and colored by value.
  - Under each child cell, an `A` or `B` names its parent. A letter is used, not a color, because color already encodes the value. In the parents' rows, the genes the child did not take are faded.
  - Which parent each gene came from is found by running the same `genetic.crossover`, with the same seed, on a genome of zeros and one of ones, so the letters come from the training's own operator.
  - The child is `genetic.crossover(parent_a, parent_b, rng)` with `rng = default_rng(DIAGRAM_SEED)`, on the whole genome; the window only shows part of it.
- **`mutation`.**
  - The same window: the child before and after `genetic.mutate(child, rng, rate, std)`, continuing the same `rng`, with the run's `mutation_rate` and `mutation_std`.
  - Mutated cells get a light outline and their change (`+0.13`) below.
  - The title states the rate and noise.
  - `DIAGRAM_SEED` is a fixed constant, chosen so that the window shows a few mutations (two to four), not zero. Seed 6 gives four, each large enough to see (0.16 to 0.25).
- **`activations`.** Three panels, tanh, the sigmoid and ReLU, on one scale (70 slide pixels per unit, x from −2.6 to 2.6), so the curves compare. Each has its formula in mathtext, dashed guides at its output's limits, what the output can be and where the function is used. Only tanh, the brain's, is drawn in the accent blue. It depends on no run, but `farm diagrams` draws it with the others, so all the slides' diagrams come from one command.
- **Command.** `farm diagrams --run DIR [--out-dir DIR]` prints one `wrote …` line per file. `NotARunError` and `DiagramError` print `farm: error: …` and exit 1, writing nothing.

*Alternative:* draw the network by reusing the pygame `BrainPainter` to a PNG. That gives no SVG, it is sized for the farm's overlay, and the deck would have a different-looking diagram than the rest.

### 8. Checks (`tests/test_deck.py`, standard library only)

`index.html` is parsed with `html.parser`.

- **Structure.**
  - 14 top-level slides, in the outline's order, each with a title (`h1` or `h2`) and a non-empty `aside.notes`.
  - The titles are listed in the test.
- **Offline.**
  - Every `src` and `href` in `index.html`, and every `url(…)` in `deck.css`, resolves to a file inside `presentation/`.
  - The exception is the videos, which must be under `assets/videos/` and named as `farm record` names them.
  - No `http:`, `https:` or `//` reference appears in `index.html`, `deck.css` or `deck.js`.
  - The vendored theme has no remote `@import` or `url(http…)`.
- **Code.** Every `code[data-source]` matches its file under the rule in decision 6. A failure names the snippet's first line and the file.
- **Facts.**
  - Every `[data-fact="key"]` element's text must equal `FACTS[key]`. `FACTS` is computed in the test from `reference/` and its config, for example:
    - `genome_size`: "306";
    - `speed.bird`: "8";
    - `factor.rabbit`: "×3.40";
    - `life_last.mouse`: "101.7 s".
  - Then every digit in the text of slides and notes, outside `pre`, `code` and `[data-fact]` elements, fails the test with 30 characters of context.
  - Numbers that are not data are written as words: "three species", "one hidden layer", "a grid of four".
- **Farm frame.** `assets/farm.png` is byte-identical to a fresh `farm snapshot --run reference --best --ticks 600` (headless, as the snapshot tests already run). Two snapshots were measured identical, about 0.8 MB.
- **Diagrams.** `tests/test_diagrams.py`, as for the charts:
  - five files, each valid SVG;
  - byte-identical twice;
  - committed equal to regenerated;
  - figure checks: 288 `weight` lines, 306 genome cells, each child gene equal to the parent its letter names, mutated cells exactly the differing ones, and each activation curve equal to its function.

*Alternative:* generate `index.html` from a template filled with the facts. The deck would always be right, but writing slides in a template language is clumsier than writing HTML, and a marked number already cannot be wrong without failing a test.

### 9. Look (`deck.css`)

- **Base.** reveal.js's `black` theme supplies the reset, typography scale and inlined Source Sans Pro. `deck.css` overrides it:
  - background `#191919` (the charts' and the brain view's surface);
  - ink `#efefef` and secondary ink `#9c9c9c`;
  - accent blue `#338ced` for links and the loop diagrams.
- **Type.** Titles are left-aligned, 64 px. Body text is 36 px, so a slide is readable at the back of a room.
- **Diagrams.** The HTML diagrams (RL loop, generation loop) are boxes and arrows in CSS and inline SVG, in the same ink and accent.
- **Code.** The monokai background is replaced by a surface one step lighter (`#232323`), so code blocks sit in the deck's palette.

## Risks / Trade-offs

- **[reveal.js 6 behaves differently from what this design assumes]** Examples: embedded mode and keyboard focus, the speaker view from `file://`, the `slidechanged` event. → The first task builds a two-slide skeleton with the bar, notes and a video. It checks all of these in Chrome before any slide is written, and the design is adjusted if one fails.
- **[The speaker view does not open from `file://` in some browser]** → README names Chrome as the browser to present with. The deck itself still works anywhere. If needed, `python -m http.server` serves it.
- **[The navigation bar has no automated test]** → Headless Chrome screenshots of every slide, and of the bar on the first, middle and last slide, are looked at during implementation. The user checks the bar by hand in the final task.
- **[The fact check is strict and slows editing]** → It is the only way to keep "every number matches the reference run" true over time. Numbers that are not data are written as words, and the failure message quotes the context.
- **[A 3-minute grid video on a 50-second slide]** → The notes say to talk over it and move on, and leaving the slide stops it.
- **[Diagram bytes depend on matplotlib and FreeType]** → Same as the charts: pinned by `uv.lock`. A test compares the committed diagrams with fresh ones; when it fails after an upgrade, draw again and commit.
- **[The deck's look depends on the browser's video and font rendering]** → The deck uses no browser-specific features besides `<video>` with H.264, which all three browsers play.

## Migration Plan

Nothing migrates. On a fresh clone, the order is `uv sync`, then `uv run farm record --run reference --milestones --grid`, then open `presentation/index.html`. Charts and diagrams are already committed.
