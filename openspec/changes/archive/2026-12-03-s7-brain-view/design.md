# Design

## Context

See proposal.md for why and specs/ for the required behavior. Facts from the code that shape the approach:

- `neuro/brain.py` imports numpy only. `forward(weights, inputs)` computes the hidden layer inside and returns only the outputs. `Weights(w1, b1, w2, b2)` holds stacked arrays of shapes `(n, 16, H)`, `(n, H)`, `(n, H, 2)` and `(n, 2)`. `Critters.weights` is one such stack for every critter of the world, in genome order.
- `World.step()` runs `forward(c.weights, self.sense())` first, then `act`. `sense()` uses no randomness, so senses computed between two steps equal the ones the next step will use. `act` turns by `turn × max_turn` and wraps the heading into [-π, π).
- `sim/senses.py` has `INPUT_NAMES` (16, in input order) and `TARGET_KINDS`. `render/frame.py` has `LINE_COLORS` per target kind. `World.sensed_targets(row)` feeds the sensor lines.
- `app.watch` sizes the window with `fit_scale(desktop, frame)` or `--scale`, renders the 2150 × 1200 frame with `FrameRenderer.render(world, overlay)`, and blits it, scaled if needed. `Overlay` carries `label`, `elite`, `highlight`, `paused` and `speed`. `Playback` holds the key state. `highlight_row(world, replay, species)` picks the highlighted row from the replay's `rank`.
- `Replay.rank` is each critter's position in its species' rank order, 0 first (genome order for `--random`). `Replay.elite` marks the elites.
- This machine's desktop is 5120 × 1440. The field fits at scale 1 with 2970 pixels to spare, so the side panel is what the user will see. A 1512 × 982 laptop fits the field at 0.70 and has no room for it.
- The best evolved brains in `reference/` have weight magnitudes with a median near 0.8, a 90th percentile near 2 and a maximum near 4.5.

## Goals / Non-Goals

**Goals:**
- One drawing function puts the brain view into any rectangle of any surface. The side panel, the corner overlay and S8's video overlay are three callers with three rectangles.
- The values shown are the brain's own: the same senses and the same forward pass as the simulation, not a second implementation.
- The simulation does not change. Rounds, runs and the reference run play exactly as before.

**Non-Goals:**
- Showing the signal flowing along the connections (weight × activation). Lines show the weights only, as S7 asks.
- Moving the HUD into the side panel. PRD §8.2 is updated instead.
- Choosing the corner or the size of the overlay at run time, or a draggable or resizable panel.
- Video recording (S8).

## Decisions

### 1. Module layout

```
src/farm/
  neuro/brain.py          # + layers(weights, inputs) -> (hidden, outputs); forward() = layers()[1]
  sim/world.py            # + World.brain_activity(row) -> BrainActivity(inputs, hidden, outputs)
  render/brain_view.py    # new: layout, colors, labels, BrainPainter.draw(surface, rect, ...)
  render/style.py         # new: sensor line colors, gauge colors and the star, moved from frame.py
  render/frame.py         # Overlay + brain, rank; corner overlay in render(); render_panel()
  app.py                  # WindowLayout and window_layout(); Playback.brain; `b`; panel composition
  cli.py                  # --brain on watch and snapshot; --empty --brain is a usage error
```

`render/style.py` holds what the frame and the brain view both draw with, so `frame.py` can import `brain_view.py` without a cycle. `layers` keeps `neuro/` free of the farm. `World.brain_activity` keeps sensing in the simulation, next to `sense()` and `sensed_targets()`, so a headless test can check the values without pygame. `brain_view.py` only draws: it gets the activations, the weights, the species name, the rank and whether the critter is an elite.

### 2. What the view shows at each tick

`World.brain_activity(row)` computes `sense()` for every critter, takes row `row`, and runs `layers` on that row's weights (`Weights(w1[row:row+1], ...)`). The result is what the critter senses now and the outputs `step()` will act on at the next tick. Sensing all 120 critters costs about as much as one tick's sensing, once per drawn frame, which is negligible next to drawing. At ×8 a frame plays 8 ticks and is drawn once.

Alternative: keep the senses and outputs the last `step()` computed. They would show the inputs of the previous tick next to the critter's current position, one tick behind the sensor lines, and the world would carry viewer state.

### 3. Layout of the diagram

The view is drawn into a rectangle. From the top: a header line with the species, the rank and a star for an elite (the same star sprite as over the elites), then the diagram:

```
 label   mark  input ─┐                     ┌─ output  turn +0.50 right
 apple   ▬     ● sin  ├──── ● hidden ───────┤
               ● cos  │     ●               └─ output  throttle 0.75
               ● prox │     ...
 fox 1   ▬     ● sin  │
 ...                  │
 energy  ▬     ●      ┘
```

- Columns at fixed fractions of the rectangle's width: input labels, input nodes, hidden nodes, output nodes, then output labels with values.
- The 16 inputs and the H hidden nodes are spread evenly over the diagram's height; the 2 outputs sit at one third and two thirds of it. The node radius and the font size follow the row spacing, with caps, so one function serves the 760 × 1200 panel (spacing near 70 px) and the 640 × 400 overlay (near 21 px).
- Each sensor group has one label (apple, fox 1, fox 2, fence, neighbor, energy) with a short bar beside it in the sensor line's color (`LINE_COLORS`), and small row labels sin, cos and prox. Energy has no sensor line: its mark is a small energy gauge, filled to the critter's energy in the gauge's colors (a plain bar in the gauge color reads as a fox's orange at half energy). Labels use the view's text color (data-viz rule: text wears text colors, a colored mark carries identity).
- Font sizes follow the row spacing with floors of 14 pixels (row labels) and 17 pixels (group labels and values), so the 640 × 400 overlay stays readable. Checked on the reference run's `best` level at ticks 300 and 900 (task 2.3).
- `brain_layout(rect, hidden)` returns the node centers. It is pure, so tests check counts and that every node lies inside the rectangle.

### 4. Colors

A diverging scale for both activations and weights, from the data-viz skill's reference pair, validated on the dark surface with its script (all checks pass):

| Role | Color |
| --- | --- |
| +1 (activation) and positive weights | blue `#338ced` |
| -1 (activation) and negative weights | red `#eb6263` |
| 0 (activation) | gray `#383838` |
| View background | `#191919`, opaque in the panel, alpha 225 in the overlay (210 let the apples behind compete with the diagram) |
| Text | `#ebebeb`; row labels `#a0a0a0` |

- `node_color(a)` interpolates linearly from the gray toward the pole of `a`'s sign by `|a|`, clipped to 1. Every node has a thin light outline, so a node at 0 stays visible on the dark background.
- `edge_style(w)` gives the color of `w`'s sign, a width from 1 to 4 pixels at the panel's size and an alpha from 30 to 230, both linear in `min(|w| / 2, 1)`. Full strength at 2 matches the evolved brains: about one weight in ten reaches it.
- Blue and red are not used in the field. The apple line is also red, but in the view it only marks the apple label, never a node or a line.

### 5. Drawing and caching

The 288 lines are the costly part and depend only on the critter's weights and the rectangle's size. `BrainPainter` keeps one transparent surface with the lines for the last (row, size) it drew, and redraws it only when the highlight moves to another critter or the size changes. Each frame then blits that layer and draws the nodes, the labels and the values on top. The fonts are created once per size.

### 6. Corner overlay and side panel

- `Overlay` gains `brain: bool` (draw the corner overlay) and `rank: np.ndarray | None`. `FrameRenderer.render` draws the overlay last, after the HUD, into the 640 × 400 rectangle 12 pixels in from the bottom and right edges of the frame. It draws it only when `brain` is set and a living critter is highlighted.
- `FrameRenderer.render_panel(world, overlay)` returns a 760 × 1200 surface: the panel background with the view in it, or the note "no critter highlighted (h)", or, when the view is hidden, "brain view hidden (b)".
- `snapshot` always uses the corner overlay: the PNG is the frame, the same pixels S8's recorder will use.

### 7. Window layout

```python
PANEL_WIDTH = 760  # in render/frame.py, which draws the panel; app.py imports it

@dataclass(frozen=True)
class WindowLayout:
    scale: float
    panel: bool
    size: tuple[int, int]

def window_layout(desktop, frame, scale, brain) -> WindowLayout:
```

- Without `--scale`: the scale stays `fit_scale(desktop, frame)`. With `brain`, the window gets the panel if `fit_scale(desktop, frame + panel)` is not smaller, so the panel never shrinks the field.
- With `--scale S`: the panel is added if `(2150 + 760) × S` fits the desktop's width.
- The layout is chosen once, when the window opens. With a panel, `watch` draws the frame and the panel side by side on one canvas and scales it once. `b` only changes what the panel shows, so the window never resizes. Without a panel, `b` turns the corner overlay on and off.
- `window_layout` is pure. The spec's numbers (2910 × 1200, no panel on 1512 × 982, 1455 × 600 at 0.5) are its tests.

Alternative: resize the window when `b` is pressed. Resizing moves the window on some systems and would make the panel's presence depend on key presses rather than on the screen.

### 8. Command line

`--brain` goes on `watch` and `snapshot`, with `--random` or `--run`. With `--empty` it is a usage error, like `--until-all-dead`. The watch help's key list gains `b`. `Playback.brain` starts from `--brain` and survives `r`, like the gauges and the species.

## Risks / Trade-offs

- 288 lines can turn into a tangle → weak weights are thin and faint, so the few strong connections stand out. Checked on snapshots of the reference run's `best` level before the user's check.
- The overlay is small on a laptop (at scale 0.70, 448 × 280 on screen, rows about 15 pixels apart) → readable at the default font sizes, and the overlay is meant for the 1920-wide videos. On this machine the panel is used.
- Drawing the view every frame costs time at ×8 → the lines are cached per critter. If a frame still takes too long, the fps drops, but the round stays the same, since playback speed never changes the round.
- The overlay covers the bottom-right fox opening and corner → it is semi-transparent, and it is off unless asked for.
