# brain-view Specification

## Purpose

Defines the brain view: a live diagram of the highlighted critter's neural network, with its activations and weights, shown beside the field or over its corner in the watch window and in snapshots, so the audience can see a network sense, think and act.

## Requirements

### Requirement: Network diagram
The brain view SHALL draw the highlighted critter's network in three columns, left to right: its 16 inputs, its hidden neurons, as many as the configuration sets, and its 2 outputs. A line SHALL join every input to every hidden neuron and every hidden neuron to every output, one per weight. A header SHALL name the critter's species and its rank in that species, 1 first, with a star for an elite.

#### Scenario: Default network
- **WHEN** the brain view shows a critter of the default configuration
- **THEN** it draws 16 input nodes, 16 hidden nodes and 2 output nodes, joined by 256 + 32 lines

#### Scenario: Another hidden size
- **WHEN** the brain view shows a critter of a run trained with 8 hidden neurons
- **THEN** it draws 8 hidden nodes, joined by 128 + 16 lines

#### Scenario: Header of the top elite
- **WHEN** the brain view shows the top elite of the birds in a replayed generation
- **THEN** its header reads bird, rank 1, with a star

### Requirement: Node colors
Each node's color SHALL show its current activation, between -1 and 1: a neutral color at 0, shading toward one color as the activation nears 1 and toward another as it nears -1. The same activation SHALL always give the same color.

#### Scenario: Extreme and neutral activations
- **WHEN** one node's activation is 1, another's is -1 and a third's is 0
- **THEN** the first two have the two end colors and the third has the neutral color

#### Scenario: An absent target
- **WHEN** the field holds no apples
- **THEN** the three apple inputs read 0 and are drawn in the neutral color

### Requirement: Connection colors
Each line's color SHALL show the sign of its weight: one color for positive weights, another for negative ones. Its thickness and opacity SHALL grow with the weight's magnitude, up to a maximum reached at a magnitude of 2. Lines SHALL not change while the view shows the same critter.

#### Scenario: Strong and weak weights
- **WHEN** a critter has a weight of 2.5, another of 2.0 and another of -0.1
- **THEN** the first two are drawn alike, in the positive color at full thickness and opacity, and the third thin and faint, in the negative color

### Requirement: Labels and values
The input nodes SHALL be labeled by sensor, in input order: apple, fox 1, fox 2, fence and neighbor, three rows each, labeled left-right, behind-ahead and far-near (sin, cos and proximity), then energy. Each sensor label SHALL be written in the view's text color, next to a mark in the color of that sensor's line in the field. The outputs SHALL be labeled turn and throttle. Turn SHALL show its value, from -1 to 1, and its direction. Throttle SHALL show the fraction of top speed, from 0 to 1.

#### Scenario: Naming a sensor's rows by what they mean
- **WHEN** the view is drawn
- **THEN** each sensor's rows read left-right, behind-ahead and far-near, not sin, cos and proximity

#### Scenario: Reading the outputs
- **WHEN** a critter's turn output is 0.5 and its throttle output is 0.5
- **THEN** the view reads turn 0.50, to the right, and throttle 0.75

#### Scenario: Turning left
- **WHEN** a critter's turn output is -0.3
- **THEN** the view reads turn -0.30, to the left

### Requirement: Live activations
At each tick, the brain view SHALL show the inputs the critter senses at that tick and the hidden and output activations its brain computes from them. These outputs SHALL be the ones the critter acts on at the next tick.

#### Scenario: Same as the senses
- **WHEN** the brain view shows a critter at some tick
- **THEN** its 16 input values equal what that critter senses at that tick

#### Scenario: Acting on the outputs shown
- **WHEN** the brain view shows a living critter with turn output t at tick T, and the world is stepped to tick T + 1
- **THEN** the critter's heading has changed by t times the maximum turn rate

### Requirement: Following the highlight
The brain view SHALL show the highlighted critter, and follow the highlight when it passes to another critter or another species. With no critter highlighted, the corner overlay SHALL not be drawn and the side panel SHALL only say that no critter is highlighted.

#### Scenario: The highlighted critter dies
- **WHEN** the highlighted critter dies and the highlight passes to the next living critter of its species
- **THEN** the brain view shows that critter, with its own rank and weights

#### Scenario: Highlight off
- **WHEN** the user presses `h` until no critter is highlighted
- **THEN** the corner overlay disappears, or the side panel says that no critter is highlighted

### Requirement: Side panel
When the watch window opens with the brain view on, it SHALL add a side panel to the right of the field if the desktop is wide enough to show the field and the panel at the field's scale. The panel SHALL be 760 pixels wide before scaling and as tall as the field, and hold the brain view. Otherwise the window SHALL have no panel.

#### Scenario: Wide desktop
- **WHEN** the user runs `farm watch --random --brain` on a 5120 × 1440 desktop
- **THEN** the window is 2910 × 1200: the field at scale 1 with the panel to its right

#### Scenario: Laptop desktop
- **WHEN** the user runs `farm watch --random --brain` on a 1512 × 982 desktop
- **THEN** the window has the same size as without `--brain`, and the brain view is the corner overlay

#### Scenario: Explicit scale
- **WHEN** the user runs `farm watch --random --brain --scale 0.5` on a 5120 × 1440 desktop
- **THEN** the window is 1455 × 600, with the panel

### Requirement: Corner overlay
Without the side panel, the brain view SHALL be drawn over the bottom-right corner of the field, 640 × 400 pixels of the frame, on a semi-transparent background through which the field stays visible. The rest of the field SHALL be drawn as without the brain view.

#### Scenario: Only the corner changes
- **WHEN** the same snapshot is written with and without `--brain`
- **THEN** the two images differ only inside the overlay's rectangle in the bottom-right corner

### Requirement: Turning the brain view on and off
`farm watch --brain` SHALL open the window with the brain view on; without `--brain`, it SHALL start off. In the watch window, `b` SHALL show or hide it. With a side panel, the window SHALL keep its size and only the panel's contents change. Without one, `b` SHALL show or hide the corner overlay. Restarting the round SHALL keep the brain view as it was.

#### Scenario: Off by default
- **WHEN** the user runs `farm watch --random`
- **THEN** no brain view is shown until the user presses `b`, which shows the corner overlay

#### Scenario: Hiding the panel's contents
- **WHEN** the user presses `b` in a window that has the side panel
- **THEN** the brain view disappears from the panel and the window keeps its size; pressing `b` again shows it

### Requirement: Brain view in snapshots
`farm snapshot --brain` SHALL draw the brain view as the corner overlay in the PNG, for the critter highlighted at the start. With `--empty`, `--brain` SHALL be a usage error, as there is no critter to show.

#### Scenario: Snapshot of a replay with its brain
- **WHEN** the user runs `farm snapshot --run DIR --level best --brain --ticks 300 --out frame.png`
- **THEN** `frame.png` is a 2150 × 1200 PNG of tick 300 with the brain view of the birds' top living critter in the bottom-right corner

#### Scenario: Nothing to show
- **WHEN** the user runs `farm watch --empty --brain`
- **THEN** the program prints a usage error that names `--brain`, and exits with a non-zero status
