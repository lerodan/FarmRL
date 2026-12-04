# Proposal

## Why

The presentation's central slide explains that each critter is a small neural network that nobody programmed: 16 senses in, 16 hidden neurons, turn and throttle out. After S6, the viewer shows what a critter senses (its sensor lines) and what it does (it moves), but not the network between the two. Slice S7 makes the network visible while it works. The highlighted critter's brain is drawn with every node lighting up as its activation changes, so the audience can watch the "fox" inputs light up and the turn output swing as a fox comes near. S8 records the videos with this view in a corner, so it has to exist first.

## What Changes

- **Brain view.** A diagram of the highlighted critter's network: its 16 inputs, its hidden neurons (16 by default) and its 2 outputs, in three columns, with every connection between consecutive layers. Each node's color shows its current activation, from one color at -1 through neutral at 0 to another at +1. Each connection's color shows the sign of its weight, and its thickness and opacity show its magnitude. The inputs are labeled by sensor: apple, fox 1, fox 2, fence, neighbor (3 inputs each: sin, cos and proximity) and energy. The group labels use the colors of the sensor lines. The outputs are labeled turn and throttle, each with its value. A header names the critter's species and rank, with a star for an elite.
- **Live activations.** The view shows the inputs the critter senses at the current tick and the hidden and output activations its brain computes from them, which are exactly what it acts on at the next tick. It follows the highlight: it switches to the next critter when the highlighted one dies, and to another species when `h` is pressed. With no critter highlighted, it shows nothing.
- **Side panel or corner overlay.** The watch window adds a side panel to the right of the field when the desktop has room for it at the field's scale, such as on a 5120 × 1440 monitor. Otherwise the view is drawn as a semi-transparent overlay in the bottom-right corner of the field, the form S8's videos will use.
- **`--brain` and `b`.** `farm watch --brain` starts with the brain view on, and `b` shows or hides it. `farm snapshot --brain` draws the corner overlay in the PNG. Without `--brain`, the watch window opens as before, and `b` shows the corner overlay.
- **Brain activations.** The brain module can return the hidden layer's activations along with the outputs, from the same forward pass.

## Capabilities

### New Capabilities

- `brain-view`: the diagram of the highlighted critter's network (layout, labels, node and connection colors, values), what it shows at each tick, which critter it follows, where it is drawn (side panel or corner overlay, in the window and in snapshots), and how `--brain` and `b` turn it on and off.

### Modified Capabilities

- `critter-brain`: a brain can report its hidden activations along with its outputs, equal to those of the forward pass.
- `farm-viewer`: the watch window is wider when it holds the brain view's side panel. Without the panel, its size is unchanged.

## Impact

- New code: `src/farm/render/brain_view.py` (drawing the view into a rectangle of a surface, pygame), plus tests.
- Changed code: `neuro/brain.py` (hidden activations), `sim/world.py` (the activations of one critter at the current tick), `render/frame.py` (the corner overlay), `app.py` (window layout with or without the panel, the `b` key), `cli.py` (`--brain`), `README.md`.
- Docs: PRD §8.2 says the side panel holds the HUD and the brain view. In S7 the HUD stays on the field, so the panel holds the brain view only. §8.3 and §8.4 gain `--brain` and `b`.
- The simulation does not change: rounds, runs, the reference run and its tests are unaffected.
- No new dependencies.
