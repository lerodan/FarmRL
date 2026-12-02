# foxes Specification

## Purpose

Defines the foxes, the scripted predators of the farm: how many there are and where they wait, when they come in, how they chase and catch critters, how they rest after a catch, and how they avoid merging into one pack. Foxes have no brain and do not learn; they are the fixed danger that the critters must learn to escape.

## Requirements

### Requirement: Fox parameters
The farm SHALL have 4 foxes by default, each with a body radius of 20 units and a speed of 5.0 units per tick. Foxes SHALL wait for a 3-second grace period and rest for 1 second (30 ticks) after each catch. Foxes SHALL have no brain, eat no apples and never starve. The number of foxes SHALL be configurable, including zero. A world without critters, the empty farm, SHALL have no foxes.

#### Scenario: Default foxes
- **WHEN** the default configuration is created
- **THEN** it has 4 foxes of radius 20 and speed 5.0, a grace period of 3 s and a rest of 1 s after a catch

#### Scenario: No foxes
- **WHEN** a world is created with a configuration of zero foxes
- **THEN** it has no foxes, and its critters live and die exactly as they would without foxes

#### Scenario: The empty farm
- **WHEN** a world is created without genomes
- **THEN** it has no foxes

### Requirement: Waiting in the corner openings
At tick 0 each fox SHALL stand at the center of a corner opening, in this order: top-left (25, 25), top-right (2125, 25), bottom-left (25, 1175), bottom-right (2125, 1175), starting over at top-left for a fifth fox. During the grace period, ticks 1 to 90 by default, foxes SHALL neither move nor catch.

#### Scenario: Foxes at the openings
- **WHEN** a world with the default configuration is created
- **THEN** its 4 foxes stand at (25, 25), (2125, 25), (25, 1175) and (2125, 1175)

#### Scenario: Grace period
- **WHEN** a world with the default configuration and 120 critters is stepped 90 times
- **THEN** every fox is still at its opening and no critter has been caught

#### Scenario: End of the grace period
- **WHEN** the same world is stepped once more, to tick 91
- **THEN** every fox has moved 5 units toward the inside of the farm

### Requirement: Entering through the gap
After the grace period, a fox SHALL first walk in a straight line from its opening to its entry point, the corner of the area where a fox's center may be inside the fence: (70, 70), (2080, 70), (70, 1130) or (2080, 1130) by default. Once there, it SHALL start chasing on the next tick.

#### Scenario: Walking in
- **WHEN** a world with the default configuration and 120 critters in the courtyard is stepped to tick 103
- **THEN** the top-left fox stands at (70, 70), having walked 63.6 units in 13 ticks

### Requirement: Chasing the nearest critter
Each tick, a fox that is inside the farm and not resting SHALL move straight toward the living critter, of any species, whose center is nearest to its own, by its speed or by the remaining distance if that is shorter. On equal distances it SHALL choose the critter that comes first in genome order. With no living critter, it SHALL stand still.

#### Scenario: Nearest critter
- **WHEN** a fox at (1000, 600) has a critter at (1100, 600) and another at (900, 450)
- **THEN** after one tick the fox stands at (1005, 600)

#### Scenario: No critters left
- **WHEN** a fox is inside the farm and every critter is dead
- **THEN** the fox does not move

### Requirement: Foxes stay inside the fence
Once inside, a fox's body SHALL stay entirely inside the fence: its center SHALL stay at least one fox radius from the edges of the area inside the fence, x from 70 to 2080 and y from 70 to 1130 by default.

#### Scenario: Pushed against the fence
- **WHEN** fox collision is resolved for a fox at (70, 600) and another at (80, 600)
- **THEN** the first fox stays at x = 70 and the second moves 15 units, to x = 95

### Requirement: Catching
A fox that is not resting, after the grace period, SHALL catch a living critter whose center is within the fox radius plus the critter radius (34 units by default). The critter SHALL die at that tick, caught. Catches SHALL be resolved after the foxes move and before the critters eat.

#### Scenario: Touching a critter
- **WHEN** catching is resolved for a fox 30 units from a living critter
- **THEN** the critter dies at that tick, caught by the fox

#### Scenario: Out of reach
- **WHEN** catching is resolved for a fox 35 units from a living critter
- **THEN** the critter is not caught

#### Scenario: Cornering a critter
- **WHEN** a critter stands still against the left fence at (64, 600) and a fox chases it from (200, 600)
- **THEN** the fox catches it at the tick it comes within 34 units, when the fox reaches x = 95

### Requirement: One critter per catch
In one tick a fox SHALL catch at most one critter, the nearest one it touches, and a critter SHALL be caught by at most one fox, the nearest one touching it. On equal distances, the fox that comes first in fox order SHALL win. A fox that loses a critter to another fox SHALL catch nothing that tick.

#### Scenario: Two critters within reach
- **WHEN** catching is resolved for a fox touching two living critters, at 10 and 20 units
- **THEN** it catches the critter at 10 units, and the other one stays alive that tick

#### Scenario: Two foxes, one critter
- **WHEN** catching is resolved for two foxes touching the same critter, at 15 and 25 units, and no other critter
- **THEN** the fox at 15 units catches it, and the other fox catches nothing and does not rest

### Requirement: Resting after a catch
For the 30 ticks after a catch, by default, the fox SHALL NOT move by itself and SHALL NOT catch; other foxes MAY still push it. It SHALL move and catch again on the 31st tick after the catch.

#### Scenario: A second critter within reach
- **WHEN** a fox catches a critter at tick t while a second critter that stands still is also within its reach
- **THEN** the second critter is still alive at tick t + 30 and is caught at tick t + 31

#### Scenario: Standing still while resting
- **WHEN** a fox with no other fox nearby catches a critter at tick t
- **THEN** its position does not change from tick t to tick t + 30

### Requirement: Foxes push each other apart
Two foxes inside the farm whose bodies overlap SHALL be pushed apart along the line between their centers, each by half the overlap, after the foxes move and before catches are resolved. Foxes and critters SHALL NOT push each other.

#### Scenario: Two overlapping foxes
- **WHEN** fox collision is resolved for two foxes inside the farm whose centers are 30 units apart
- **THEN** each moves 5 units away from the other, and their centers end 40 units apart

#### Scenario: Chasing the same critter
- **WHEN** two foxes start at the same point inside the farm and chase the same distant critter for 60 ticks
- **THEN** after every tick their centers are at least 39 units apart
