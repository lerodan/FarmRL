# Spec Delta

## MODIFIED Requirements

### Requirement: Drawn farm
The frame SHALL show, from bottom to top: the farm background and its gate (requirements "Farm background" and "The gate opens for each fox"), the apples, the critters, the foxes, the highlighted critter's ring and sensor lines, the critters' energy gauges, then the stars over the elites. Each apple, critter and fox SHALL sit on its own shadow (requirement "Shadows under the sprites"). The background SHALL be the same in every run, whatever the round seed.

#### Scenario: Same farm for every seed
- **WHEN** two frames of the empty farm are rendered at tick 0 with different round seeds
- **THEN** their pixels are identical everywhere except where apples and their shadows are drawn

#### Scenario: Critters above apples
- **WHEN** a critter stands on an apple it cannot eat
- **THEN** the critter's sprite is drawn over the apple

#### Scenario: Foxes above critters
- **WHEN** a resting fox overlaps a living critter
- **THEN** the fox's sprite is drawn over the critter's

#### Scenario: Stars on top
- **WHEN** a fox overlaps the star over an elite's head
- **THEN** the star is drawn over the fox

### Requirement: Foxes on screen
Each fox on the field SHALL be drawn with `fox.png`, upright, centered on its position and scaled to fit a square as wide as its body (40 units by default), from the tick it arrives, including while it stands in an opening. A fox that has not arrived SHALL NOT be drawn. Foxes SHALL have no heading marker and no energy gauge.

#### Scenario: Foxes at the start
- **WHEN** a frame is rendered for a world with the default configuration at tick 0
- **THEN** no fox sprite is drawn

#### Scenario: The first fox in the gate
- **WHEN** a frame is rendered for a world with the default configuration at tick 90
- **THEN** one fox sprite is drawn, centered on the gate's center (1075, 1175)

#### Scenario: Foxes at the start of an older run
- **WHEN** a frame is rendered at tick 0 for a world with `foxes.entry` set to `corners`
- **THEN** 4 fox sprites are drawn, centered on the four corner openings

#### Scenario: Fox sprite size
- **WHEN** the fox sprite is loaded with the default configuration
- **THEN** it fits a 40 × 40 square and touches at least two opposite sides of it

## ADDED Requirements

### Requirement: Farm background
The background SHALL show a lawn painted without a tile grid over the whole world, the courtyard as one dirt patch with rounded corners, and a wooden fence along the border, closed at the corners, with the gate's posts around its opening in the middle of the bottom fence. With `foxes.entry` set to `corners`, the fence SHALL leave the four corner openings clear instead. The background SHALL darken slightly toward its edges.

#### Scenario: Dirt courtyard on a green lawn
- **WHEN** the background is rendered with the default configuration
- **THEN** the pixel at the courtyard's center, (1075, 600), is dirt colored, with more red than green, and the pixel at (400, 600), on the lawn, is green, with more green than red

#### Scenario: Fence on every side
- **WHEN** the background is rendered with the default configuration
- **THEN** wooden fence runs along the top, left and right sides from one corner to the next, and along the bottom side from each corner to the gate

#### Scenario: Gate in the middle of the bottom fence
- **WHEN** the background is rendered with the default configuration
- **THEN** the gate is centered on x = 1075 and lies within the bottom row of tiles, between y = 1100 and y = 1200

#### Scenario: Closed corners
- **WHEN** the background is rendered with the default configuration
- **THEN** fence is drawn over the center of every corner tile, (25, 25), (2125, 25), (25, 1175) and (2125, 1175)

#### Scenario: Corner openings of an older run
- **WHEN** the background is rendered with `foxes.entry` set to `corners`
- **THEN** no fence is drawn over the center of any corner opening, and the lawn shows there

### Requirement: The gate opens for each fox
The gate SHALL be closed, except that it SHALL open before each fox arrives in it, stay open while the fox walks in, and close after. Foxes that arrive close together, such as the first foxes, SHALL find it open all along. Its state SHALL depend only on the tick and on the ticks at which foxes arrive. With `foxes.entry` set to `corners`, and on the empty farm, it SHALL stay closed.

#### Scenario: Closed at the start
- **WHEN** a frame is rendered for a world with the default configuration at tick 0
- **THEN** the gate is drawn closed

#### Scenario: Open for the first foxes
- **WHEN** frames are rendered for a world with the default configuration at every tick from 90 to 180
- **THEN** the gate is drawn fully open in every one, while the first four foxes come in

#### Scenario: Closed between new foxes
- **WHEN** frames are rendered for a world with the default configuration at ticks 600 and 690
- **THEN** the gate is drawn closed at tick 600 and fully open at tick 690, when the fifth fox arrives

#### Scenario: The same gate in a snapshot
- **WHEN** a round is played to tick 150 in the watch window and, separately, written by `farm snapshot` at tick 150
- **THEN** both frames show the gate in the same state

#### Scenario: Closed for an older run
- **WHEN** frames are rendered for a world with `foxes.entry` set to `corners` at every tick from 0 to 700
- **THEN** the gate is drawn closed in every one

### Requirement: Shadows under the sprites
Each apple, each living critter and each fox SHALL be drawn over a soft, dark, semi-transparent shadow, centered horizontally on it and lower than its center. A sprite's shadow SHALL be drawn before the sprites of its own kind, so a sprite is never covered by a shadow of its own kind. Dead critters SHALL cast no shadow.

#### Scenario: Shadow under a critter
- **WHEN** a frame shows a single living critter on the lawn, away from apples and foxes
- **THEN** the lawn just below the critter's sprite is darker than in the same frame without the critter

#### Scenario: No shadow for a dead critter
- **WHEN** a frame is rendered for a world in which one critter has died, with nothing else near where it stood
- **THEN** the background shows unchanged where it stood: neither its sprite nor its shadow is drawn

#### Scenario: Shadows do not cover sprites of their kind
- **WHEN** one critter stands just above another, so that the upper one's shadow falls where the lower one stands
- **THEN** the lower critter's sprite is drawn over that shadow, not under it
