# Spec Delta

## MODIFIED Requirements

### Requirement: Three species
The farm SHALL have three species with these defaults. Bird: speed 8.0 units per tick, 6 s of energy per apple, a 15 s maximum reserve. Rabbit: 6.75, 8 s, 20 s. Mouse: 6.25, 15 s, 35 s. All species SHALL share a body radius of 14 units, a maximum turn rate of 0.2 rad per tick, and 40 critters per species.

#### Scenario: Default species
- **WHEN** the default configuration is created
- **THEN** it lists bird, rabbit and mouse with the speeds, energy per apple and maximum reserves above, 40 critters each, a body radius of 14 and a maximum turn rate of 0.2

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
- **THEN** they move 8.0, 6.75 and 6.25 units

### Requirement: Energy drain and starvation
Energy SHALL be measured in seconds of life left and SHALL drop by one second per simulated second, one tick's worth each tick. A critter whose energy reaches 0 SHALL die of starvation at that tick.

#### Scenario: Starving without food
- **WHEN** a world runs with critters that never eat
- **THEN** every bird starves at tick 450, every rabbit at tick 600, and every mouse at tick 1050

### Requirement: Dead critters leave the field
A dead critter SHALL no longer move, eat, collide, or be sensed by other critters. It SHALL stay in the world's records.

#### Scenario: After starving
- **WHEN** a bird starves at tick 450 and the world runs 30 more ticks
- **THEN** its position does not change, and no other critter's nearest-critter inputs describe it

### Requirement: Per-critter records
The world SHALL record, for every critter: its species, whether it is alive, its energy, its count of apples eaten, and, once it dies, the tick and the cause of its death. The cause SHALL be starvation or being caught by a fox.

#### Scenario: Record of a starved critter
- **WHEN** a bird that ate 2 apples starves at tick 810
- **THEN** its record shows species bird, not alive, 2 apples eaten, died at tick 810 of starvation

#### Scenario: Record of a caught critter
- **WHEN** a mouse that ate 5 apples is caught by a fox at tick 700
- **THEN** its record shows species mouse, not alive, 5 apples eaten, died at tick 700, caught

#### Scenario: Record of a living critter
- **WHEN** a critter is still alive
- **THEN** its record shows it alive, with no tick or cause of death
