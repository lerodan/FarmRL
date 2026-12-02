# critters Specification

## Purpose

Defines the critters' bodies and lives on the farm: the three species and their trade-offs, where critters spawn, how brain outputs move them, how they stay inside the fence and avoid overlapping, how they eat, gain and lose energy, and starve, and what is recorded about each critter during a round.

## Requirements

### Requirement: Three species
The farm SHALL have three species with these defaults. Bird: speed 8.0 units per tick, 4 s of energy per apple, a 10 s maximum reserve. Rabbit: 6.75, 8 s, 20 s. Mouse: 5.75, 15 s, 35 s. All species SHALL share a body radius of 14 units, a maximum turn rate of 0.2 rad per tick, and 40 critters per species.

#### Scenario: Default species
- **WHEN** the default configuration is created
- **THEN** it lists bird, rabbit and mouse with the speeds, energy per apple and maximum reserves above, 40 critters each, a body radius of 14 and a maximum turn rate of 0.2

### Requirement: One critter per genome
A world SHALL get one critter for each genome it is given, grouped by species, in the order the genomes are given. Each species SHALL receive exactly its configured number of genomes. A world given no genomes SHALL have no critters and behave as the empty farm.

#### Scenario: Full population
- **WHEN** a world is created with 40 genomes for each of the three species
- **THEN** it holds 120 critters, 40 of each species

#### Scenario: Wrong number of genomes
- **WHEN** a world is created with 39 genomes for the rabbits
- **THEN** creation fails with an error that names the rabbits and the expected number of genomes

#### Scenario: No genomes
- **WHEN** a world is created without genomes
- **THEN** it holds no critters, and its apples behave exactly as in the empty farm

### Requirement: Spawning in the courtyard
At tick 0 every critter SHALL lie entirely inside the courtyard, with no two bodies overlapping, at a random position and a random heading drawn from the round's seed, with its energy reserve full. Positions SHALL be assigned without regard to species, so the species are mixed. The apples of a seed SHALL be the same with or without critters.

#### Scenario: Spawn area
- **WHEN** a world with the default configuration and 120 critters is created
- **THEN** every critter center lies within x from 814 to 1336 and y from 414 to 786, and every pair of centers is at least 28 units apart

#### Scenario: Species are mixed
- **WHEN** a world with the default configuration and 120 critters is created
- **THEN** every species has critters both left and right of the courtyard's center line

#### Scenario: Spawn follows the seed
- **WHEN** two worlds are created with the same genomes, one pair with the same seed and one pair with different seeds
- **THEN** the same seed gives identical positions and headings, and different seeds give different ones

#### Scenario: Critters do not change the apples
- **WHEN** two worlds are created with the same seed, one with critters and one without
- **THEN** both hold the same apples at the same positions at tick 0

#### Scenario: Too many critters for the courtyard
- **WHEN** a configuration asks for 400 critters per species
- **THEN** creating it fails with an error that says the critters do not fit in the courtyard

### Requirement: Movement from brain outputs
Each tick, a living critter SHALL first turn by its turn output times the maximum turn rate, then move forward along its new heading by its throttle times its species speed, where throttle is `(throttle output + 1) / 2`, between 0 and 1. A positive turn SHALL turn the critter clockwise on screen, toward its right.

#### Scenario: Outputs of zero
- **WHEN** a bird heading toward increasing x gets turn output 0 and throttle output 0 for one tick
- **THEN** its heading is unchanged and it moves 4.0 units toward increasing x

#### Scenario: Full turn
- **WHEN** a critter gets turn output 1 for one tick
- **THEN** its heading increases by 0.2 rad before it moves

#### Scenario: Speed follows the species
- **WHEN** a bird, a rabbit and a mouse get throttle output 1 for one tick
- **THEN** they move 8.0, 6.75 and 5.75 units

### Requirement: Staying inside the fence
A critter's body SHALL stay entirely inside the fence: its center SHALL stay at least one body radius away from the edges of the area inside the fence, x from 64 to 2086 and y from 64 to 1136 by default. A critter that moves into the fence SHALL stop at it, keep its heading, and move freely along it.

#### Scenario: Driving into the fence
- **WHEN** a critter near the left fence heads toward decreasing x at full throttle for 30 ticks
- **THEN** its center stops at x = 64 and its y does not change

### Requirement: Soft collision
Two living critters whose bodies overlap SHALL be pushed apart along the line between their centers, each by half the overlap, whatever their species. Pushes from several neighbors SHALL add up. Collisions SHALL be resolved after critters move, and a pushed critter SHALL still stay inside the fence. Dead critters SHALL NOT collide.

#### Scenario: Two overlapping critters
- **WHEN** collision is resolved for two critters whose centers are 20 units apart, with no other critter near
- **THEN** each moves 4 units away from the other along the line between them, and their centers end 28 units apart

#### Scenario: Critters at the same point
- **WHEN** collision is resolved for two critters at exactly the same position
- **THEN** they end 28 units apart, and the result is the same every time

#### Scenario: A crowd spreads out
- **WHEN** 20 critters at random positions inside a 100 × 100 square in the middle of the farm are resolved for collision 30 times without moving
- **THEN** no two of them overlap by more than 1 unit

#### Scenario: Dead critters do not block
- **WHEN** a living critter overlaps a dead one
- **THEN** collision moves neither of them

### Requirement: Eating
A living critter whose energy is below its species maximum SHALL eat an apple whose center is within its body radius plus the apple radius (24 units by default). The apple SHALL leave the field at once, the critter SHALL gain its species' energy per apple, and its count of apples eaten SHALL increase by one.

#### Scenario: Touching an apple
- **WHEN** eating is resolved for a rabbit with 10 s of energy and an apple 20 units from its center
- **THEN** the apple leaves the field, the rabbit's energy becomes 18 s, and its apples eaten count is 1

#### Scenario: Not touching
- **WHEN** eating is resolved for a hungry rabbit and an apple 25 units from its center
- **THEN** the apple stays on the field and the rabbit's energy does not change

### Requirement: Full critters do not eat
A critter whose energy equals its species maximum SHALL NOT eat. The apple SHALL stay on the field for another critter.

#### Scenario: Full reserve
- **WHEN** eating is resolved for a bird with a full reserve and an apple 10 units from its center
- **THEN** the apple stays on the field and the bird's apples eaten count does not change

### Requirement: Energy never exceeds the maximum
Eating SHALL never raise a critter's energy above its species maximum. The part of an apple's energy above the maximum SHALL be lost.

#### Scenario: Capped gain
- **WHEN** eating is resolved for a mouse with 30 s of energy (of a 35 s maximum) touching an apple worth 15 s
- **THEN** the mouse's energy becomes 35 s, and the apple leaves the field

### Requirement: One apple per critter, one critter per apple
In one tick a critter SHALL eat at most one apple, the nearest one it touches, and an apple SHALL be eaten by at most one critter, the nearest hungry one touching it. On equal distances, the critter that comes first in genome order SHALL win. A critter that loses an apple SHALL eat nothing that tick.

#### Scenario: Two critters, one apple
- **WHEN** eating is resolved for two hungry critters touching the same apple, at 10 and 20 units from it
- **THEN** the critter at 10 units eats the apple and the other eats nothing

#### Scenario: One critter, two apples
- **WHEN** eating is resolved for a hungry critter touching two apples, at 5 and 15 units
- **THEN** it eats the apple at 5 units and the other apple stays on the field

### Requirement: Energy drain and starvation
Energy SHALL be measured in seconds of life left and SHALL drop by one second per simulated second, one tick's worth each tick. A critter whose energy reaches 0 SHALL die of starvation at that tick.

#### Scenario: Starving without food
- **WHEN** a world runs with critters that never eat
- **THEN** every bird starves at tick 300, every rabbit at tick 600, and every mouse at tick 1050

### Requirement: Order within a tick
Each tick SHALL run, in order: sense, think (one batched forward pass), turn and move, resolve collisions, resolve eating, drain energy, resolve starvation, then spawn apples.

#### Scenario: Eating just in time
- **WHEN** a hungry critter with one tick of energy left touches an apple during a tick
- **THEN** it eats before its energy drains, and it is still alive after the tick

### Requirement: Dead critters leave the field
A dead critter SHALL no longer move, eat, collide, or be sensed by other critters. It SHALL stay in the world's records.

#### Scenario: After starving
- **WHEN** a bird starves at tick 300 and the world runs 30 more ticks
- **THEN** its position does not change, and no other critter's nearest-critter inputs describe it

### Requirement: Per-critter records
The world SHALL record, for every critter: its species, whether it is alive, its energy, its count of apples eaten, and, once it dies, the tick and the cause of its death. In this slice the only cause SHALL be starvation; S3 adds being caught by a fox.

#### Scenario: Record of a starved critter
- **WHEN** a bird that ate 2 apples starves at tick 540
- **THEN** its record shows species bird, not alive, 2 apples eaten, died at tick 540 of starvation

#### Scenario: Record of a living critter
- **WHEN** a critter is still alive
- **THEN** its record shows it alive, with no tick or cause of death
