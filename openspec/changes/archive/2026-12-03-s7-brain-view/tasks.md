# Tasks

## 1. Brain activations

- [x] 1.1 Add `layers(weights, inputs) -> (hidden, outputs)` to `neuro/brain.py` and make `forward` return its outputs (design §1); verify with tests for "Hidden layer of one brain" (hidden equals `tanh(inputs · W1 + b1)` computed by hand, outputs equal `forward`) and "Many brains at once" (row k equals brain k alone, 120 brains), that every existing test in `tests/test_brain.py` passes, and that `neuro/` still imports no farm module
- [x] 1.2 Add `World.brain_activity(row)` returning the row's inputs, hidden activations and outputs at the current tick (design §2); verify with tests for "Same as the senses" (inputs equal `world.sense()[row]`), outputs equal `forward` on that row, and "Acting on the outputs shown" (after one step the critter's heading has changed by turn × max turn, wrapped into [-π, π)), on a default world with random brains at tick 0 and after 200 ticks

## 2. Drawing the brain view

- [x] 2.1 Create `render/brain_view.py` with `node_color(a)`, `edge_style(w)`, `output_texts(turn, throttle)` and `brain_layout(rect, hidden)` (design §3 and §4); verify with tests for "Extreme and neutral activations" (1 → blue `#338ced`, -1 → red `#eb6263`, 0 → gray `#383838`, the same value always the same color), "Strong and weak weights" (2.5 and 2.0 alike at full width and alpha, -0.1 thin, faint and red), "Reading the outputs" (turn 0.50 to the right, throttle 0.75), "Turning left" (turn -0.30 to the left), and layouts of 16/16/2 and 16/8/2 nodes, every center inside the rectangle, for a 760 × 1200 and a 640 × 400 rectangle
- [x] 2.2 Add `BrainPainter.draw(surface, rect, activity, weights, species, rank, elite)` that draws the header, the lines from a cached layer, the nodes, the sensor labels with their color marks, and the output values (design §3 to §5); verify with tests that it draws 256 + 32 lines for the default brain and 128 + 16 for 8 hidden neurons ("Default network", "Another hidden size"), that the pixel at each node's center has `node_color` of its activation, that the apple inputs of a world with no apples are drawn in the neutral color ("An absent target"), that the header of the birds' top elite reads bird, rank 1, with a star ("Header of the top elite"), and that the line layer is rebuilt only when the critter or the size changes
- [x] 2.3 Look at the brain view of the reference run's `best` level, drawn by a snapshot at ticks 300 and 900, before the window exists; verify that the labels do not overlap, strong weights stand out from weak ones, and the values are readable in both the 760 × 1200 and the 640 × 400 rectangle, adjusting the sizes in design §3 if not

## 3. Corner overlay and side panel

- [x] 3.1 Add `brain` and `rank` to `Overlay`, draw the corner overlay last in `FrameRenderer.render` for the highlighted living critter, and add `FrameRenderer.render_panel(world, overlay)` (design §6); verify with tests for "Only the corner changes" (frames with and without the overlay are equal outside the 640 × 400 bottom-right rectangle and differ inside it), no overlay when no critter is highlighted or the highlighted species is wiped out ("Highlight off"), "The highlighted critter dies" (after the top elite dies, the view shows the next critter in rank order, with its own rank), and the panel's notes for no highlight and for a hidden view
- [x] 3.2 Add `PANEL_WIDTH`, `WindowLayout` and `window_layout(desktop, frame, scale, brain)` to `app.py`, and draw the frame and the panel side by side in `watch` (design §7); verify with tests for "Wide desktop" (2910 × 1200 with the panel), "Laptop desktop" (1512 × 982: no panel, the same size as without the brain view), "Explicit scale" (0.5: 1455 × 600 with the panel), "Large desktop with the side panel", and that without the brain view every existing window-size test still passes
- [x] 3.3 Add `Playback.brain`, toggled by `b` in `handle_events`, kept by `r`; verify with tests for "Off by default", "Hiding the panel's contents" (the window layout does not change when `b` is pressed), toggling the corner overlay without a panel, and that a restart keeps the brain view as it was

## 4. Command line and documentation

- [x] 4.1 Add `--brain` to `farm watch` and `farm snapshot`, a usage error with `--empty`, and `b` in the watch help's key list (design §8); verify with subprocess tests for "Snapshot of a replay with its brain" (`--run DIR --level best --brain --ticks 300` writes a 2150 × 1200 PNG whose bottom-right corner differs from the same snapshot without `--brain`), `--random --brain`, and "Nothing to show" for `watch` and `snapshot` with `--empty --brain`
- [x] 4.2 Document the brain view in `README.md` ("Watching a run": `--brain`, the `b` key, side panel or corner overlay, what the colors mean, an example with the reference run) and the PRD (§8.2: the panel holds the brain view, the HUD stays on the field; §8.3 and §8.4: `--brain` and `b`); verify every documented command runs as written

## 5. Integration checks

- [x] 5.1 Run `uv run pytest`, `uv run ruff check`, `uv run ruff format --check` and `openspec validate s7-brain-view --strict`; verify all pass, and that `tests/test_reference.py` still passes, as the simulation did not change
- [x] 5.2 Ask the user to run `uv run farm watch --run reference --level best --brain`, follow the highlighted bird, then press `h` for the other species and `b` to hide and show the view; verify the user confirms that the inputs and outputs change as the critter approaches an apple or a fox (S7 "Done when")

## Workflow follow-up

- Commit only when the user asks.
- Archive the change with `/openspec-archive-change` after the user has confirmed task 5.2.
