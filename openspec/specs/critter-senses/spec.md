# critter-senses Specification

## Purpose

Defines what a critter perceives each tick and how it is encoded as the 16 inputs of its brain: the nearest apple, the two nearest foxes, the nearest point on the fence, the nearest other critter, and its own energy. Senses are one of the two choices the POC makes for the critters; everything else is left to evolution.

## Requirements

### Requirement: Sixteen inputs in a fixed order
Each living critter SHALL sense 16 values each tick, in this order: nearest apple (inputs 1–3), nearest fox (4–6), second-nearest fox (7–9), nearest point on the fence (10–12), nearest other critter (13–15), and energy (16). Sensing SHALL read the world as it stands at the start of the tick, before any critter moves.

#### Scenario: Input vector
- **WHEN** a world with 120 critters is sensed
- **THEN** each living critter gets a vector of 16 values, laid out as above

### Requirement: Egocentric target encoding
Each target SHALL be encoded as three values: `sin(angle)`, `cos(angle)` and proximity `1 - distance / D`. The angle is measured from the critter's heading to the line between the two centers; positive angles turn clockwise on screen, toward the critter's right. D is the world diagonal (about 2462.2 by default).

#### Scenario: Apple straight ahead
- **WHEN** a critter at (1000, 600) heads toward increasing x and the nearest apple is at (1100, 600)
- **THEN** its apple inputs are sin 0, cos 1, and proximity 1 - 100 / D

#### Scenario: Apple to the left
- **WHEN** a critter at (1000, 600) heads toward increasing x and the nearest apple is at (1000, 500)
- **THEN** its apple inputs are sin -1, cos 0, and proximity 1 - 100 / D

#### Scenario: Apple behind
- **WHEN** a critter at (1000, 600) heads toward increasing x and the nearest apple is at (900, 600)
- **THEN** its apple inputs are sin 0, cos -1, and proximity 1 - 100 / D

#### Scenario: Same view anywhere on the farm
- **WHEN** a critter at (300, 300) heads toward increasing y and the nearest apple is at (300, 400)
- **THEN** its apple inputs are sin 0, cos 1, and proximity 1 - 100 / D, the same as the apple straight ahead

### Requirement: Absent targets
A target that does not exist SHALL read as sin 0, cos 0 and proximity 0, as if it were infinitely far away in no particular direction.

#### Scenario: No apples on the field
- **WHEN** a critter is sensed while the field holds no apples
- **THEN** its apple inputs are 0, 0 and 0

#### Scenario: Last critter alive
- **WHEN** a critter is sensed while every other critter is dead
- **THEN** its nearest-critter inputs are 0, 0 and 0

### Requirement: Nearest apple
Inputs 1–3 SHALL describe the apple on the field whose center is nearest to the critter's center.

#### Scenario: Two apples
- **WHEN** a critter at (1000, 600) heading toward increasing x has one apple at (1000, 400) and another at (1050, 600)
- **THEN** its apple inputs describe the apple at (1050, 600)

### Requirement: Fox inputs
Inputs 4–6 SHALL describe the nearest fox and inputs 7–9 the second-nearest fox, by distance between centers, among every fox on the field, including foxes still standing in an opening. A fox that does not exist, or has not arrived yet, SHALL read as an absent target.

#### Scenario: Farm without foxes
- **WHEN** a world configured with zero foxes is sensed
- **THEN** inputs 4 to 9 of every critter are 0

#### Scenario: Two nearest of four foxes
- **WHEN** a critter at (1000, 600) heads toward increasing x, with foxes at (1100, 600), (1000, 400), (1600, 600) and (300, 600)
- **THEN** its inputs 4 to 6 are sin 0, cos 1 and proximity 1 - 100 / D, and its inputs 7 to 9 are sin -1, cos 0 and proximity 1 - 200 / D

#### Scenario: Before the first fox
- **WHEN** a world with the default configuration is sensed at tick 0
- **THEN** inputs 4 to 9 of every critter are 0, as no fox has come in through the gate yet

#### Scenario: Foxes waiting in the openings
- **WHEN** a world with `foxes.entry` set to `corners` is sensed at tick 0
- **THEN** inputs 4 to 9 of every critter describe the two foxes, among the four waiting in the openings, nearest to it, and none of them reads as absent

#### Scenario: A single fox
- **WHEN** a world configured with one fox is sensed at tick 90, when the fox stands in the gate
- **THEN** inputs 4 to 6 of every critter describe that fox, and inputs 7 to 9 are 0

### Requirement: Nearest point on the fence
Inputs 10–12 SHALL describe the point on the edge of the area inside the fence that is nearest to the critter's center. The openings, the gate or the corner openings, SHALL count as fence, since critters cannot leave the area inside it.

#### Scenario: Near the left fence
- **WHEN** a critter at (100, 600) heads toward increasing x
- **THEN** its fence inputs describe the point (50, 600): sin 0, cos -1, and proximity 1 - 50 / D

#### Scenario: Near the top fence
- **WHEN** a critter at (1000, 80) heads toward increasing x
- **THEN** its fence inputs describe the point (1000, 50): sin -1, cos 0, and proximity 1 - 30 / D

#### Scenario: In front of the gate
- **WHEN** a critter at (1075, 1100) heads toward increasing x
- **THEN** its fence inputs describe the point (1075, 1150) on the gate: sin 1, cos 0, and proximity 1 - 50 / D

### Requirement: Nearest other critter
Inputs 13–15 SHALL describe the living critter, of any species, whose center is nearest to the critter's center. A critter SHALL never sense itself, and dead critters SHALL NOT be sensed.

#### Scenario: Nearest neighbor of another species
- **WHEN** a bird at (1000, 600) has a mouse at (1040, 600) and another bird at (1000, 700)
- **THEN** the bird's nearest-critter inputs describe the mouse

#### Scenario: Dead critters are not sensed
- **WHEN** the critter nearest to a bird is dead and the next one is alive
- **THEN** the bird's nearest-critter inputs describe the living one

### Requirement: Energy input
Input 16 SHALL be the critter's energy divided by its species' maximum reserve, between 0 and 1.

#### Scenario: Full reserve
- **WHEN** a critter is sensed at tick 0
- **THEN** its energy input is 1

#### Scenario: Partly empty
- **WHEN** a rabbit with 5 seconds of energy left (of a 20-second maximum) is sensed
- **THEN** its energy input is 0.25

### Requirement: Sensed targets
For each living critter, the world SHALL report the point each target sensor reads: the nearest apple, the nearest and second-nearest fox, the nearest point on the fence and the nearest other critter, or no point for an absent target. Encoding these points as in "Egocentric target encoding" SHALL give exactly the critter's inputs 1–15.

#### Scenario: Points of a hand-placed scene
- **WHEN** a critter at (1000, 700) has apples at (1100, 700) and (1000, 300), foxes at (1000, 500), (1600, 700) and (300, 700), and another critter at (1000, 750)
- **THEN** its sensed targets are the apple (1100, 700), the foxes (1000, 500) and (1600, 700), the fence point (1000, 1150) and the critter (1000, 750)

#### Scenario: Absent targets have no point
- **WHEN** a critter is the last one alive and the field holds no apples
- **THEN** its apple and nearest-critter targets have no point

#### Scenario: Targets match the inputs
- **WHEN** a world with the default configuration has played 300 ticks of a round with random brains
- **THEN** for every living critter, encoding its sensed targets gives its inputs 1–15 exactly
