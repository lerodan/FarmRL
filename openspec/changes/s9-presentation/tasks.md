# Tasks

## 1. reveal.js skeleton and the navigation bar

- [x] 1.1 Vendor reveal.js 6.0.2 (design §1). Run `npm pack reveal.js@6.0.2` in a scratch directory and copy into `presentation/vendor/reveal.js/`, unchanged:
  - `dist/reveal.js`, `reveal.css`, `reset.css` and `theme/black.css`;
  - `plugin/notes.js`, `plugin/highlight.js` and `plugin/highlight/monokai.css`.

  Verify that the folder holds exactly those seven files, about 1.7 MB in all, each byte-identical to the package's file, and that `black.css` has no remote `@import` or `url(http…)`.
- [x] 1.2 Write a two-slide skeleton (design §2 to §4):
  - `index.html`: a slide with a note, and a slide with a note and a video;
  - `deck.css`: the deck above a 56 px bar, the palette of design §9;
  - `deck.js`: the reveal.js config, the bar, `blur()` after use, video restart on entering a slide and pause on leaving, and the missing-video box.

  Verify with headless Chrome (`--screenshot` and `--dump-dom` with `--virtual-time-budget`) on `#/0` and `#/1`:
  - the bar sits under a 16:9 slide;
  - the picker reads "1 / 2" and "2 / 2";
  - Previous is disabled on the first slide and Next on the last;
  - with the videos folder renamed in a scratch copy of the deck, the video slide shows the missing-file box with the `farm record` command.
- [x] 1.3 Add `tests/test_deck.py` with the offline checks (design §8):
  - every `src` and `href` in `index.html` and every `url(…)` in `deck.css` resolves inside `presentation/`, except videos under `assets/videos/` named as `farm record` names them;
  - no `http:`, `https:` or `//` reference in `index.html`, `deck.css` or `deck.js`;
  - the vendored theme loads nothing remote.

  Verify that the tests pass on the skeleton, and that each fails when a CDN `<script>` or a link to a missing image is added in a scratch copy.
- [x] 1.4 Ask the user to open the skeleton in Chrome from the file system and try:
  - the arrow keys and space;
  - the bar's buttons and picker, then the arrow keys again (focus must not stick to the picker);
  - S for the speaker view;
  - the video slide.

  Verify that the user confirms each works. If one does not, adjust design §2 to §4 before writing slides (the reveal.js 6 risk in design).

  *Done by deferral:* the user chose to check the skeleton's keys, bar, speaker view and video during the rehearsal of task 4.2. Before that, a headless Chrome session driven over the DevTools protocol checked them: keys, buttons, picker, focus, video start and stop, reload, and the speaker view connecting and following the deck.
- [x] 1.5 Add a "Presenting" section to `README.md`:
  - record the videos first (`uv run farm record --run reference --milestones --grid`);
  - open `presentation/index.html` in Chrome;
  - the bar and the keys; S for the speaker view;
  - works offline.

  Verify that the steps work as written on the skeleton.

## 2. `farm diagrams`

- [x] 2.1 Create `src/farm/diagrams.py` with `DiagramError`, the genome loading from `run.best()` (first species, best first), and `network_figure` (design §7): three columns, six labeled input groups, turn and throttle, 288 lines colored by sign with opacity and width by `min(|w| / FULL_WEIGHT, 1)`, weakest first, gid `weight`. Colors, groups, row labels and `FULL_WEIGHT` come from `render/brain_view.py`. Verify with tests in a new `tests/test_diagrams.py`:
  - "Reading the network diagram": 16, 16 and 2 nodes, and 288 `weight` lines;
  - each line's color matches the sign of its weight in the reference run's best bird.
- [x] 2.2 Add `genome_figure` (design §7): the four blocks in matrix shape (16 × 16, 1 × 16, 16 × 2, 1 × 2), each labeled with its name and gene count, and the flat strip of 306 with block brackets and "306 genes", colored red–gray–blue clipped at ±`FULL_WEIGHT`. Verify with a test for "Reading the genome diagram": 306 cells in each of the two rows, in genome order (cell k's color comes from gene k), and labels 256, 16, 32, 2 and 306.
- [x] 2.3 Add `crossover_figure` and `mutation_figure` (design §7):
  - the first 24 genes, labeled "genes 0–23 of 306";
  - the child made by `genetic.crossover`, then `genetic.mutate` on the same `default_rng(DIAGRAM_SEED)`, with the run's `mutation_rate` and `mutation_std`;
  - `A`/`B` letters under the child;
  - mutated cells outlined, with their change shown;
  - rate and noise in the title.

  Choose `DIAGRAM_SEED` so that the window shows two to four mutations. Verify with tests:
  - "Reading the crossover diagram": each child gene equals the gene of the parent its letter names;
  - "Reading the mutation diagram": the outlined genes are exactly those that differ, and the stated rate and noise are 0.1 and 0.2;
  - the window shows two to four mutations.
- [x] 2.4 Add `write_diagrams(run, out_dir)` (deterministic SVG: `rc_context(charts.STYLE)`, `metadata={"Date": None}`) and the `diagrams` subcommand (`--run`, `--out-dir`, default `presentation/assets/diagrams`; errors exit 1 and write nothing). Add "diagrams" to the help test in `tests/test_app.py`. Verify with tests:
  - "Diagrams of the reference run" into `tmp_path` (four files, each parses as SVG);
  - "Drawing again" (byte-identical twice);
  - "Not a run" (`--run docs`);
  - a run without `best.npz`;
  - `farm --help` lists `diagrams`.
- [x] 2.5 Render the reference run's diagrams into a scratch directory, convert them to PNG with headless Chrome, and look at them at slide size. Check against the dataviz anti-patterns and verify that:
  - labels do not overlap;
  - the 288 lines read as structure, not noise;
  - the genome's blocks and the crossover's letters are readable from the back of a room.

  Adjust sizes in design §7 if not.
- [x] 2.6 Run `uv run farm diagrams --run reference`, add the test that the committed diagrams equal freshly drawn ones, and document the command in `README.md` (a "Diagrams" section next to "Charts") and PRD §8.4. Verify that `git status` shows the four SVGs, that the new test passes, and that the documented command runs as written.

## 3. The slides

- [x] 3.1 Make `presentation/assets/farm.png` with `uv run farm snapshot --run reference --best --ticks 600 --out presentation/assets/farm.png`. Add the test that it equals a fresh snapshot (design §8). Verify that the test passes, and that it fails against a snapshot at another tick.
- [x] 3.2 Replace the skeleton with the 12 slides of design §5: titles in order, a speaker note on each, empty bodies. Add to `tests/test_deck.py`:
  - the structure check (12 top-level slides, the titles of design §5 in order, a non-empty note each);
  - the `FACTS` table computed from `reference/`;
  - the fact check (marked values equal `FACTS`, no unmarked digit outside `pre`, `code` and `[data-fact]`, failures quoting 30 characters of context);
  - the snippet check (contiguous runs between `...` lines, in order, in the named file).

  Verify that the tests pass, and that each check fails on a scratch copy with an unmarked number, a wrong fact, and a changed snippet line.
- [x] 3.3 Write slides 1 to 4 and their notes (design §5): the teaser video, the RL loop and gradients against evolution in HTML, the farm with `farm.png` and the species table, and the 16 senses and fitness. Every number is marked with its fact. Verify that `tests/test_deck.py` passes, and check headless screenshots of each slide at 1920 × 1080 for overflow and overlap.
- [x] 3.4 Write slides 5 to 8 and their notes: the network diagram with the HTML equations and the `layers` snippet, the genome diagram and its sum, the generation loop in HTML with the `next_generation` snippet, and the crossover and mutation diagrams. Verify that `tests/test_deck.py` passes, including both snippets, and check headless screenshots of each slide for overflow, and that the code fits without scrolling.
- [x] 3.5 Write slides 9 to 12 and their notes: the grid video, the fitness chart, what each species learned with the lifetimes and factors from `reference/eval.csv`, and the limits and next steps with the selfish herd as an open question. Verify that `tests/test_deck.py` passes, and check headless screenshots of each slide.
- [x] 3.6 Review the whole deck for a 10-minute talk:
  - each note at most about 130 words, about 50 seconds spoken;
  - one idea per slide;
  - the same palette and type on all slides.

  Take headless screenshots of all 12 slides at 1920 × 1080 and at 1280 × 800, and look at them. Verify that nothing overflows or overlaps at either size and that the bar stays visible.
- [x] 3.7 Update the docs to S9:
  - PRD §9: the 12-slide outline for 10 minutes, the navigation bar, the selfish herd as an open question;
  - PRD §11: S5 measured as met;
  - `docs/SLICES.md` S9: what was delivered;
  - `README.md`'s current state: S9.

  Verify that the PRD, SLICES and README describe the same deck, outline and commands.
- [x] 3.8 Add slide 5, "How a neural network works", for newcomers (design §5): one neuron in inline SVG, with the apple and the fox as inputs, a positive and a negative weight, a bias and tanh, its equation in HTML, and three cards (a neuron, a network, learning). The slides 5 to 12 of tasks 3.4 and 3.5 become 6 to 13. Add its title to the structure check, and update the proposal, the spec, design §5 and §8, PRD §9, `docs/SLICES.md` and `README.md` to 13 slides. Verify that `tests/test_deck.py` passes, that the notes still total about 10 minutes, and check headless screenshots of all 13 slides at 1920 × 1080 and at 1280 × 800.
- [x] 3.9 Rewrite slide 2's right column around fitness instead of gradients (design §5): `fitness = ticks alive`, a timeline from the round's start to starving or being caught, the round's length for a survivor, and how evolution uses the score. Drop the gradient wording from slides 5 and 13, and shorten slide 4's score card, now that slide 2 explains fitness. Update the proposal, the spec and PRD §9. Verify that `tests/test_deck.py` passes and check headless screenshots of slides 2, 4, 5 and 13 at both sizes.
- [x] 3.10 Add slide 6, "Activation functions", for newcomers (design §5 and §7): an `activations` diagram in `farm diagrams`, tanh beside the sigmoid and ReLU on one scale, with a test that each curve is its function and only tanh is in color; and on the slide, why tanh suits the turn and the throttle. Slides 6 to 13 become 7 to 14. Update the proposal, both specs, the design, PRD §8.4 and §9, `docs/SLICES.md` and `README.md` to 14 slides, five diagrams and about 11 minutes. Verify that the tests pass and check headless screenshots of all 14 slides at 1920 × 1080 and at 1280 × 800.
- [x] 3.11 Write out the forward pass on slide 7 for newcomers (design §5 and §6): replace the matrix equations with one hidden neuron's sum, a weight times each named sense plus a bias inside tanh, a term per row, and the turn as the same sum over the hidden values; the note under the code says each `einsum` is all those sums at once. Update PRD §9. Verify that `tests/test_deck.py` passes and check headless screenshots of slide 7 at 1920 × 1080 and at 1280 × 800.

## 4. Integration checks

- [x] 4.1 Run `uv run pytest`, `uv run ruff check`, `uv run ruff format --check` and `openspec validate s9-presentation --strict`. Verify that all pass, including `tests/test_deck.py`, `tests/test_diagrams.py`, `tests/test_charts.py` and `tests/test_reference.py`.
- [ ] 4.2 Ask the user to rehearse the talk: open `presentation/index.html` in Chrome from the file system, with the network off, and go through the 14 slides with the bar, the keyboard and the speaker view (S). Verify that the user confirms all of the following (S9 "Done when"):
  - every slide shows;
  - both videos play from their start and stop on leaving;
  - the numbers read right;
  - the talk fits about 11 minutes.

## Workflow follow-up

- Commit only when the user asks.
- Archive the change with `/openspec-archive-change` after the user has confirmed task 4.2.
